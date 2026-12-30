import {
  AddEquation, BackSide, BoxGeometry, ClampToEdgeWrapping, CustomBlending, InstancedBufferAttribute, InstancedBufferGeometry, Matrix4, Mesh, OneFactor, OneMinusSrcAlphaFactor,
  Quaternion, ShaderMaterial, TextureLoader, Vector2, Vector3,
} from 'three';
import grimeUrl from '../assets/grime.webp?url';

/** One stain: a box standing on the surface it dirties. `size` is width, height and how far it reaches in and out. */
export interface Stain { at: Vector3; normal: Vector3; cell: number; size: [number, number, number]; roll: number; strength: number }

const OUT = new Vector3(0, 0, 1);
const UP = new Vector3(0, 1, 0);

/** Damp, rain streaks and street dirt over a whole stage. Laid on the finished picture like bullet holes, but set once and for all. */
export class Grime {
  readonly mesh: Mesh<InstancedBufferGeometry, ShaderMaterial>;
  count = 0;

  constructor() {
    const map = new TextureLoader().load(grimeUrl);
    map.wrapS = map.wrapT = ClampToEdgeWrapping;
    this.mesh = new Mesh(new InstancedBufferGeometry(), new ShaderMaterial({
      side: BackSide, depthTest: false, depthWrite: false, transparent: true, blending: CustomBlending, blendEquation: AddEquation, blendSrc: OneFactor, blendDst: OneMinusSrcAlphaFactor,
      uniforms: { tDepth: { value: null }, tColor: { value: null }, tGrime: { value: map }, unproject: { value: new Matrix4() }, eye: { value: new Vector3() }, screen: { value: new Vector2() }, pixel: { value: 0 } },
      vertexShader: /* glsl */ `
        attribute vec4 iAt, iTurn, iLook;
        uniform vec3 eye;
        varying vec4 vAt, vTurn, vLook;
        vec3 spin(vec4 q, vec3 v) { return v + 2.0 * cross(q.xyz, cross(q.xyz, v) + q.w * v); }
        void main() {
          vAt = iAt; vTurn = iTurn; vLook = iLook;
          float far = distance(eye, iAt.xyz);
          vLook.w *= 1.0 - smoothstep(70.0, 95.0, far);
          gl_Position = far > 95.0 ? vec4(2.0, 2.0, 2.0, 1.0) : projectionMatrix * viewMatrix * vec4(iAt.xyz + spin(iTurn, position * vec3(iLook.xy, iAt.w)), 1.0);
        }`,
      fragmentShader: /* glsl */ `
        varying vec4 vAt, vTurn, vLook;
        uniform sampler2D tDepth, tColor, tGrime;
        uniform mat4 unproject; uniform vec3 eye; uniform vec2 screen; uniform float pixel;
        vec3 spin(vec4 q, vec3 v) { return v + 2.0 * cross(q.xyz, cross(q.xyz, v) + q.w * v); }
        void main() {
          vec2 uv = gl_FragCoord.xy / screen;
          vec4 h = unproject * vec4(vec3(uv, texture2D(tDepth, uv).x) * 2.0 - 1.0, 1.0);
          vec3 wp = h.xyz / h.w;
          vec3 n = cross(dFdx(wp), dFdy(wp));
          n /= max(length(n), 1e-9);
          vec3 p = spin(vec4(-vTurn.xyz, vTurn.w), wp - vAt.xyz);
          vec2 q = p.xy / vLook.xy + 0.5;
          if (abs(p.z) > vAt.w * 0.5 || q.x < 0.0 || q.y < 0.0 || q.x > 1.0 || q.y > 1.0) discard;
          vec3 face = spin(vTurn, vec3(0.0, 0.0, 1.0));
          float on = smoothstep(0.25, 0.7, dot(n, face)) * smoothstep(0.5, 0.35, abs(p.z) / vAt.w);
          vec3 v = eye - wp;
          float far = length(v);
          float lod = clamp(log2(512.0 / min(vLook.x, vLook.y) * far * pixel / max(0.25, dot(v / far, face))) - 0.4, 0.0, 5.0);
          float id = floor(vLook.z + 0.5);
          vec4 m = textureLod(tGrime, (vec2(mod(id, 4.0), 3.0 - floor(id / 4.0)) + q) / 4.0, lod);
          vec4 base = texture2D(tColor, uv);
          float a = (1.0 - pow(1.0 - m.a, 2.6)) * vLook.w * on * clamp(base.a, 0.0, 1.0);
          gl_FragColor = vec4(base.rgb * pow(m.rgb * 2.0, vec3(1.9)) * a, a);
        }`,
    }));
    this.mesh.frustumCulled = false;
    this.mesh.renderOrder = -1;
  }

  set(stains: Stain[]): void {
    const n = this.count = stains.length;
    const [at, turn, look] = [new Float32Array(n * 4), new Float32Array(n * 4), new Float32Array(n * 4)];
    const x = new Vector3();
    stains.forEach((s, i) => {
      const q = new Quaternion();
      if (Math.abs(s.normal.y) > 0.9) q.setFromUnitVectors(OUT, UP);
      else {
        x.crossVectors(UP, s.normal).normalize();
        q.setFromRotationMatrix(new Matrix4().makeBasis(x, new Vector3().crossVectors(s.normal, x), s.normal));
      }
      q.multiply(new Quaternion().setFromAxisAngle(OUT, s.roll));
      at.set([s.at.x, s.at.y, s.at.z, s.size[2]], i * 4);
      turn.set([q.x, q.y, q.z, q.w], i * 4);
      look.set([s.size[0], s.size[1], s.cell, s.strength], i * 4);
    });
    this.mesh.geometry.dispose();
    const g = new InstancedBufferGeometry();
    const box = new BoxGeometry(1, 1, 1);
    g.index = box.index;
    g.setAttribute('position', box.getAttribute('position'));
    g.setAttribute('iAt', new InstancedBufferAttribute(at, 4));
    g.setAttribute('iTurn', new InstancedBufferAttribute(turn, 4));
    g.setAttribute('iLook', new InstancedBufferAttribute(look, 4));
    g.instanceCount = n;
    this.mesh.geometry = g;
    this.mesh.visible = n > 0;
  }
}
