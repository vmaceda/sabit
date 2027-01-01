import {
  ACESFilmicToneMapping, Color, DepthTexture, FogExp2, HalfFloatType, HemisphereLight, type Material, Mesh, MeshStandardMaterial, PCFSoftShadowMap,
  PMREMGenerator, PerspectiveCamera, Matrix4, Scene, SRGBColorSpace, UnsignedIntType, Vector2, Vector3, WebGLRenderTarget, WebGLRenderer,
} from 'three';
import { CSM } from 'three/addons/csm/CSM.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { Pass } from 'three/addons/postprocessing/Pass.js';
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { VIEW_SPLASH } from '../fx/Splash';
import { AtmospherePass } from '../world/AtmospherePass';
import { type Look, MANILA_LOOK, NEUTRAL } from '../world/Look';
import { createSky, dressSky } from '../world/Sky';
import { carvePatch } from '../world/Carve';
import { weatherDefine, weatherPatch } from '../world/Surface';
import { Lamps } from './Lamps';
import type { SettingsManager } from './SettingsManager';
import { damp } from './math';

export const FIXED_DT = 1 / 60;
const MAX_STEPS = 4;

/** Direction from the ground towards the sun, and its colour. Every shader holds these same objects, so a new look only has to change them. */
const SUN_DIR = new Vector3(...MANILA_LOOK.sun.direction).normalize();
const SUN_COLOR = new Color(MANILA_LOOK.sun.color);

const FINISH_SHADER = {
  uniforms: {
    tDiffuse: { value: null }, focus: { value: 0 }, damage: { value: 0 }, danger: { value: 0 }, speed: { value: 0 }, time: { value: 0 }, aspect: { value: 1 },
    soften: { value: 0 }, tView: { value: null }, white: { value: 0 },
    gain: { value: new Vector3(1, 1, 1) }, lift: { value: new Vector3() }, saturation: { value: 1 }, contrast: { value: 1 },
    tDepth: { value: null }, unproject: { value: new Matrix4() }, before: { value: new Matrix4() }, smear: { value: 0 }, splash: { value: new Vector3() },
  },
  vertexShader: /* glsl */ `varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
  fragmentShader: /* glsl */ `
    varying vec2 vUv;
    uniform sampler2D tDiffuse, tView;
    uniform float soften;
    uniform float focus, damage, danger, speed, time, aspect, white, saturation, contrast, smear;
    uniform vec3 gain, lift;
    uniform sampler2D tDepth;
    uniform mat4 unproject, before;
    ${VIEW_SPLASH.head}
    float h(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
    void main() {
      vec2 c = vUv - 0.5;
      float r2 = dot(c * vec2(aspect, 1.0), c * vec2(aspect, 1.0));
      // Radial chromatic aberration: nothing at the crosshair, strong at the rim.
      float ca = (0.0012 + focus * 0.017 + damage * 0.012 + speed * 0.004) * r2 * 2.0;
      vec3 col;
      col.r = texture2D(tDiffuse, vUv - c * ca * 1.6).r;
      col.g = texture2D(tDiffuse, vUv).g;
      col.b = texture2D(tDiffuse, vUv + c * ca * 1.6).b;
      if (smear > 0.001) {
        // Where this spot of the world was one frame ago, for part of the shutter time. Never on the gun or round the crosshair.
        float keep = (1.0 - clamp(texture2D(tView, vUv).a, 0.0, 1.0)) * smoothstep(0.002, 0.05, r2);
        vec4 w = unproject * vec4(vec3(vUv, texture2D(tDepth, vUv).x) * 2.0 - 1.0, 1.0);
        vec4 p = before * vec4(w.xyz / w.w, 1.0);
        vec2 v = p.w > 0.0 ? (p.xy / p.w * 0.5 + 0.5 - vUv) * smear * keep : vec2(0.0);
        float far = length(v);
        v *= min(1.0, 0.03 / max(far, 1e-5));
        if (far > 0.0008) {
          vec3 sum = col;
          float n = 1.0;
          for (int i = 1; i <= 7; i++) {
            vec2 q = vUv + v * (float(i) / 7.0);
            float k = 1.0 - clamp(texture2D(tView, q).a, 0.0, 1.0);
            sum += texture2D(tDiffuse, q).rgb * k;
            n += k;
          }
          col = sum / n;
        }
      }
      if (soften > 0.02) {
        // Busy hands: the world behind the gun goes slightly out of focus, least of all around the crosshair.
        float gun = texture2D(tView, vUv).a;
        float amount = soften * (0.25 + 0.75 * smoothstep(0.01, 0.3, r2)) * (1.0 - gun);
        vec3 soft = col;
        float w = 1.0;
        for (int i = 0; i < 12; i++) {
          float a = float(i) * 2.39996;
          vec2 p = vUv + vec2(cos(a) / aspect, sin(a)) * sqrt((float(i) + 0.5) / 12.0) * 0.0075 * amount;
          float k = 1.0 - clamp(texture2D(tView, p).a, 0.0, 1.0);
          soft += texture2D(tDiffuse, p).rgb * k;
          w += k;
        }
        col = mix(col, soft / w, clamp(amount * 3.0, 0.0, 1.0));
      }
      if (focus + speed > 0.02) {
        vec3 blur = vec3(0.0);
        float len = (focus * 0.03 + speed * 0.035) * r2;
        for (int i = 1; i <= 5; i++) blur += texture2D(tDiffuse, vUv - c * len * float(i)).rgb;
        col = mix(col, blur / 5.0, clamp(r2 * 1.6, 0.0, 0.7) * clamp(focus + speed, 0.0, 1.0));
      }
      col = max(vec3(0.0), col * gain + lift);
      ${VIEW_SPLASH.body}
      col = 0.18 * pow(col / 0.18, vec3(contrast));
      float l = dot(col, vec3(0.2126, 0.7152, 0.0722));
      col = max(vec3(0.0), mix(vec3(l), col, saturation));
      col = mix(col, vec3(l) * vec3(0.82, 1.0, 1.08), focus * 0.5);
      col *= 1.0 - (0.42 + focus * 0.75) * smoothstep(0.18, 0.95, r2);
      float pulse = danger * (0.6 + 0.4 * sin(time * 6.0));
      col = mix(col, vec3(0.75, 0.04, 0.02) * (0.25 + l), smoothstep(0.12, 0.8, r2) * clamp(damage * 0.85 + pulse * 0.45, 0.0, 0.9));
      col = mix(col, vec3(1.5, 1.46, 1.36), white);
      col += (h(vUv * 917.0 + fract(time) * 31.0) - 0.5) * 0.012;
      gl_FragColor = vec4(col, 1.0);
    }`,
};

/** Draws the world and the first-person layer into their own multisampled targets. */
class ScenePass extends Pass {
  private readonly nothing = new Scene();
  constructor(private readonly engine: Engine) {
    super();
    this.needsSwap = false;
  }
  override render(renderer: WebGLRenderer): void {
    const e = this.engine;
    renderer.setRenderTarget(e.sceneTarget);
    renderer.clear();
    renderer.render(e.scene, e.camera);
    renderer.setRenderTarget(e.viewTarget);
    renderer.setClearColor(0x000000, 0);
    renderer.clear();
    // Something is drawn even when nothing is held: a multisampled target only reaches its texture after a draw, so a bare clear would leave the last weapon on screen.
    renderer.shadowMap.autoUpdate = false;
    renderer.render(e.viewVisible ? e.viewScene : this.nothing, e.viewCamera);
    renderer.shadowMap.autoUpdate = true;
  }
}

function chip(gl: WebGLRenderingContext | WebGL2RenderingContext): string {
  const info = gl.getExtension('WEBGL_debug_renderer_info');
  return String(gl.getParameter(info ? info.UNMASKED_RENDERER_WEBGL : gl.RENDERER) ?? '');
}

export class Engine {
  readonly renderer: WebGLRenderer;
  readonly scene = new Scene();
  readonly camera = new PerspectiveCamera(88, 1, 0.08, 620);
  /** First-person layer: separate, so weapons never clip into walls. */
  readonly viewScene = new Scene();
  readonly viewCamera = new PerspectiveCamera(54, 1, 0.01, 12);
  viewVisible = false;
  readonly sceneTarget: WebGLRenderTarget;
  readonly viewTarget: WebGLRenderTarget;
  atmosphere!: AtmospherePass;
  timeScale = 1;
  fps = 60;
  /** Post-process drivers, 0..1. */
  /** Blood across the view: how much, for how long, and which pattern. */
  readonly splash = new Vector3();
  readonly fx = { focus: 0, damage: 0, danger: 0, speed: 0, soften: 0, white: 0 };
  onFixed: ((dt: number) => void) | null = null;
  onFrame: ((dt: number, alpha: number) => void) | null = null;
  /** Runs right before the main render, for secondary cameras such as the scope. */
  onPreRender: ((renderer: WebGLRenderer) => void) | null = null;

  private composer!: EffectComposer;
  private bloom!: UnrealBloomPass;
  private finish!: ShaderPass;
  private csm: CSM | null = null;
  private readonly lit = new Set<MeshStandardMaterial>();
  readonly lamps = new Lamps();
  private readonly sky = createSky(SUN_DIR);
  private look: Look = MANILA_LOOK;
  private readonly fill = new HemisphereLight();
  private skyLight: WebGLRenderTarget | null = null;
  private readonly before = new Matrix4();
  private readonly unproject = new Matrix4();
  private last = 0;
  private acc = 0;
  private time = 0;
  /** Dynamic resolution factor, lowered when the GPU cannot hold the frame rate. */
  private dynScale = 1;
  private slowTime = 0;
  private crawlTime = 0;
  /** The graphics chip the browser draws with, as it names it. */
  readonly gpu: string;
  /** The browser draws with the processor instead of a graphics chip, which is far too slow for a match. */
  readonly software: boolean;

  constructor(readonly container: HTMLElement, private readonly settings: SettingsManager) {
    this.renderer = new WebGLRenderer({ antialias: false, powerPreference: 'high-performance', stencil: false });
    const r = this.renderer;
    this.gpu = chip(r.getContext());
    this.software = /swiftshader|llvmpipe|softpipe|software|basic render/i.test(this.gpu);
    if (this.software) settings.ceiling = 'low';
    r.outputColorSpace = SRGBColorSpace;
    r.toneMapping = ACESFilmicToneMapping;
    r.toneMappingExposure = 1.02;
    r.shadowMap.enabled = true;
    r.shadowMap.type = PCFSoftShadowMap;
    r.autoClear = false;
    r.info.autoReset = false;
    container.appendChild(r.domElement);

    this.sceneTarget = new WebGLRenderTarget(4, 4, { type: HalfFloatType, samples: 0, depthTexture: new DepthTexture(4, 4, UnsignedIntType) });
    this.viewTarget = new WebGLRenderTarget(4, 4, { type: HalfFloatType, samples: 0 });

    this.scene.fog = new FogExp2('#b98468', 0.0016);
    this.scene.add(this.sky);
    this.scene.add(this.fill);
    this.setLook(MANILA_LOOK);
    settings.onChange((_, key) => {
      if (key === 'quality') this.applyQuality();
    });
    addEventListener('resize', () => this.resize());
  }

  get canvas(): HTMLCanvasElement {
    return this.renderer.domElement;
  }

  /** Call after the world exists. */
  initPipeline(puddles: ConstructorParameters<typeof AtmospherePass>[3], wetness: { value: number }): void {
    this.atmosphere = new AtmospherePass(this.camera, this.sceneTarget, this.viewTarget, puddles, wetness, { direction: SUN_DIR, color: SUN_COLOR });
    this.composer = new EffectComposer(this.renderer, new WebGLRenderTarget(4, 4, { type: HalfFloatType }));
    this.bloom = new UnrealBloomPass(new Vector2(4, 4), 0.34, 0.65, 1.05);
    this.finish = new ShaderPass(FINISH_SHADER);
    this.composer.addPass(new ScenePass(this));
    this.composer.addPass(this.atmosphere);
    this.composer.addPass(this.bloom);
    this.composer.addPass(this.finish);
    this.composer.addPass(new OutputPass());
    this.applyQuality();
  }

  /** A flash of lightning, 0..1. */
  lightning = 0;

  /** Every lit material in the main scene must be patched by the CSM, or it would receive each cascade light in full. */
  registerMaterial(...materials: Material[]): void {
    for (const m of materials) {
      if (!(m instanceof MeshStandardMaterial) || this.lit.has(m)) continue;
      this.lit.add(m);
      this.patchMaterial(m);
    }
  }

  /** Lets go of materials that are about to be freed with their stage. */
  forgetMaterial(...materials: Material[]): void {
    for (const m of materials) {
      this.lit.delete(m as MeshStandardMaterial);
      this.csm?.shaders.delete(m);
    }
  }

  /** Sun, sky, air and colour of a stage. */
  setLook(look: Look): void {
    this.look = look;
    for (const m of this.lit) if (this.lampDefine(m)) m.needsUpdate = true;
    SUN_DIR.set(...look.sun.direction).normalize();
    this.shade(look);
    this.bakeEnvironment();
  }

  /** Changing weather: the same stage in another light. Costs next to nothing, but what shines back from the sky is only worked out again with `bake`. */
  blend(look: Look, bake: boolean): void {
    this.look = look;
    this.shade(look);
    if (bake) this.bakeEnvironment();
    else this.scene.environmentIntensity = look.environment;
  }

  private shade(look: Look): void {
    SUN_COLOR.set(look.sun.color);
    const fog = this.scene.fog as FogExp2;
    fog.color.set(look.air.far);
    fog.density = look.air.farDensity;
    this.fill.color.set(look.fill.sky);
    this.fill.groundColor.set(look.fill.ground);
    this.fill.intensity = look.fill.power;
    dressSky(this.sky, look, this.settings.preset.cloudSteps);
    if (this.csm) {
      this.csm.lightDirection.copy(SUN_DIR).negate();
      this.csm.lightIntensity = look.sun.power;
      for (const l of this.csm.lights) { l.color.copy(SUN_COLOR); l.intensity = look.sun.power; }
    }
    this.atmosphere?.setLook(look);
    if (this.finish) this.grade();
  }

  private grade(): void {
    const g = this.look.grade ?? NEUTRAL;
    const u = this.finish.uniforms as Record<string, { value: unknown }>;
    (u.gain?.value as Vector3).set(...g.gain);
    (u.lift?.value as Vector3).set(...g.lift);
    (u.saturation as { value: number }).value = g.saturation;
    (u.contrast as { value: number }).value = g.contrast;
  }

  private patchMaterial(m: MeshStandardMaterial): void {
    if (!this.csm) return;
    this.csm.setupMaterial(m);
    this.lampDefine(m);
    weatherDefine(m, this.settings.preset.weathering);
    const extra = m.userData.shaderPatch as Material['onBeforeCompile'] | undefined;
    // CSM owns onBeforeCompile, so material-specific edits are chained behind it.
    const base = m.onBeforeCompile;
    m.onBeforeCompile = (shader, renderer) => {
      base.call(m, shader, renderer);
      this.lamps.patch(shader);
      weatherPatch(shader);
      extra?.call(m, shader, renderer);
      if (m.userData.carve) carvePatch(shader);
    };
    if (extra) m.customProgramCacheKey = () => `patched-${m.uuid}-${this.csm?.cascades ?? 0}`;
  }

  /** Stages without street lamps never pay for them. True when the shader has to change. */
  private lampDefine(m: MeshStandardMaterial): boolean {
    const on = (this.look.lamps ?? 0) > 0;
    const defines = ((m as { defines?: Record<string, unknown> }).defines ??= {});
    if ('LAMPS' in defines === on) return false;
    if (on) defines.LAMPS = '';
    else delete defines.LAMPS;
    return true;
  }

  registerScene(): void {
    this.scene.traverse((o) => {
      if (o instanceof Mesh) this.registerMaterial(...(Array.isArray(o.material) ? (o.material as Material[]) : [o.material as Material]));
    });
  }

  applyQuality(): void {
    const q = this.settings.preset;
    this.dynScale = this.software ? 0.55 : 1;
    this.slowTime = this.crawlTime = 0;
    if (this.csm) {
      for (const l of this.csm.lights) l.dispose();
      this.csm.remove();
      this.csm.dispose();
    }
    this.csm = new CSM({
      camera: this.camera, parent: this.scene, cascades: q.cascades, maxFar: q.shadowDistance, mode: 'practical', shadowMapSize: q.shadowMapSize,
      lightDirection: SUN_DIR.clone().negate(), lightIntensity: this.look.sun.power, lightNear: 1, lightFar: 420, lightMargin: 130, shadowBias: -0.0004,
    });
    for (const l of this.csm.lights) {
      l.color.copy(SUN_COLOR);
      l.shadow.normalBias = 0.035;
    }
    for (const m of this.lit) {
      // Drop compiled programs: three would otherwise reuse one bound to the previous CSM's uniforms.
      m.dispose();
      this.patchMaterial(m);
      m.needsUpdate = true;
    }
    const samples = q.msaa;
    for (const t of [this.sceneTarget, this.viewTarget]) {
      t.samples = samples;
      t.dispose();
    }
    this.bloom.enabled = q.bloom;
    dressSky(this.sky, this.look, q.cloudSteps);
    this.grade();
    this.atmosphere.configure(this.csm, q.fogSteps, q.reflectionSteps);
    this.resize();
  }

  /** Re-derives cascade splits after the camera's FOV changes. */
  setFov(fov: number): void {
    if (Math.abs(this.camera.fov - fov) < 0.01) return;
    const jump = Math.abs(fov - this.csmFov) > 2;
    this.camera.fov = fov;
    this.camera.updateProjectionMatrix();
    if (jump) {
      this.csmFov = fov;
      this.csm?.updateFrustums();
    }
  }
  private csmFov = 0;
  private blurReady = false;

  /** Call when the camera jumps, so the jump is not smeared. */
  cut(): void {
    this.blurReady = false;
  }

  resize(): void {
    const w = Math.max(1, this.container.clientWidth);
    const h = Math.max(1, this.container.clientHeight);
    const pr = Math.min(devicePixelRatio || 1, this.settings.preset.pixelRatio) * this.dynScale;
    this.renderer.setPixelRatio(pr);
    this.renderer.setSize(w, h);
    this.composer.setPixelRatio(pr);
    this.composer.setSize(w, h);
    this.sceneTarget.setSize(Math.floor(w * pr), Math.floor(h * pr));
    this.viewTarget.setSize(Math.floor(w * pr), Math.floor(h * pr));
    this.camera.aspect = this.viewCamera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this.viewCamera.updateProjectionMatrix();
    (this.finish.uniforms.aspect as { value: number }).value = Math.min(1.6, w / h);
    this.csm?.updateFrustums();
  }

  start(): void {
    this.last = performance.now();
    this.renderer.setAnimationLoop((now) => this.tick(now));
  }

  private tick(now: number): void {
    const raw = (now - this.last) / 1000;
    this.last = now;
    const dt = Math.min(Math.max(raw, 0.0001), 0.1);
    this.fps = damp(this.fps, 1 / Math.max(raw, 0.001), 2, dt);
    this.adaptResolution(raw);
    this.acc += dt;
    let steps = 0;
    while (this.acc >= FIXED_DT && steps < MAX_STEPS) {
      this.onFixed?.(FIXED_DT);
      this.acc -= FIXED_DT;
      steps++;
    }
    if (steps === MAX_STEPS) this.acc = Math.min(this.acc, FIXED_DT);
    this.onFrame?.(dt, Math.min(1, this.acc / FIXED_DT));
    this.render(dt);
  }

  private render(dt: number): void {
    this.time += dt * this.timeScale;
    this.camera.updateMatrixWorld();
    this.sky.position.copy(this.camera.position);
    (this.sky.material.uniforms.time as { value: number }).value = this.time;
    this.fill.intensity = this.look.fill.power * (1 + this.lightning * 9);
    (this.sky.material.uniforms.bolt as { value: number }).value = this.lightning;
    this.csm?.update();
    this.paceShadows();
    this.atmosphere.time = this.time;
    const u = this.finish.uniforms as Record<string, { value: number }>;
    (this.finish.uniforms.splash as { value: Vector3 }).value.copy(this.splash);
    u.focus!.value = this.fx.focus;
    u.damage!.value = this.fx.damage;
    u.danger!.value = this.fx.danger;
    u.speed!.value = this.fx.speed;
    u.soften!.value = this.fx.soften;
    u.white!.value = this.fx.white;
    (this.finish.uniforms.tView as { value: unknown }).value = this.viewTarget.texture;
    u.time!.value = performance.now() / 1000;
    // Blur of a camera turn: 40% of the frame's movement at most, evened out so a slow machine does not smear.
    const now = this.unproject.multiplyMatrices(this.camera.projectionMatrix, this.camera.matrixWorldInverse).clone();
    (this.finish.uniforms.before as { value: Matrix4 }).value.copy(this.before);
    (this.finish.uniforms.unproject as { value: Matrix4 }).value.copy(now).invert();
    (this.finish.uniforms.tDepth as { value: unknown }).value = this.sceneTarget.depthTexture;
    u.smear!.value = this.settings.values.motionBlur && this.settings.preset.motionBlur && this.blurReady ? 0.4 * Math.min(1, 1 / 60 / Math.max(dt, 1 / 240)) : 0;
    this.before.copy(now);
    this.blurReady = true;
    this.renderer.info.reset();
    this.onPreRender?.(this.renderer);
    this.composer.render(dt);
  }

  /** Shadows are over half the work of a frame, so weaker machines draw one cascade at a time. A cascade not drawn keeps its old map and the place that belongs to it. */
  private paceShadows(): void {
    const every = this.settings.preset.shadowEvery;
    this.frame++;
    const eye = this.camera.matrixWorld.elements;
    this.csm?.lights.forEach((l, i) => {
      const s = l.shadow;
      s.autoUpdate = every === 1;
      if (every === 1) return;
      const seen = (this.shadowSeen[i] ??= [0, 0, 0, 0, 0, 0]);
      const now = [eye[8], eye[9], eye[10], eye[12], eye[13], eye[14]] as number[];
      const turned = Math.hypot(...[0, 1, 2].map((k) => (now[k] as number) - (seen[k] as number)));
      const moved = Math.hypot(...[3, 4, 5].map((k) => (now[k] as number) - (seen[k] as number)));
      s.needsUpdate = !s.map || (this.frame + i) % every === 0 || turned > 0.12 || moved > 1.5 + i * 2;
      if (s.needsUpdate) this.shadowSeen[i] = now;
    });
  }
  private frame = 0;
  /** Where the camera looked from and to when each cascade was last drawn. */
  private readonly shadowSeen: number[][] = [];

  private adaptResolution(raw: number): void {
    // Ignore tab switches and loading hitches; react only to a sustained low frame rate. One long frame counts for little, a row of them for a lot.
    if (raw > 1.5 || document.hidden) return;
    const spent = Math.min(raw, 0.5);
    this.slowTime = raw > 1 / 48 ? this.slowTime + spent : Math.max(0, this.slowTime - raw * 0.5);
    // Browsers that save power hold every page at 30 frames, which is no reason to give up detail.
    this.crawlTime = raw > 1 / 26 ? this.crawlTime + spent : Math.max(0, this.crawlTime - raw);
    const crawls = raw > 1 / 26;
    const floor = crawls ? 0.55 : 0.76;
    if (this.slowTime > 2.5 && this.dynScale > floor) {
      this.slowTime = 0;
      this.dynScale = Math.max(floor, this.dynScale - (raw > 0.1 ? 0.45 : crawls ? 0.24 : 0.12));
      this.resize();
    } else if (this.crawlTime > 6 && this.dynScale <= 0.55) {
      this.crawlTime = 0;
      this.settings.stepDown();
    }
    // The lower resolution gets three seconds to help before detail goes.
    if (this.dynScale > 0.55) this.crawlTime = Math.min(this.crawlTime, 3);
  }

  private bakeEnvironment(): void {
    const pmrem = new PMREMGenerator(this.renderer);
    const s = new Scene();
    const sky = createSky(SUN_DIR);
    dressSky(sky, this.look, this.settings.preset.cloudSteps);
    // The sun disc is already a real light; clamping it avoids fireflies in the prefiltered map.
    sky.material.fragmentShader = sky.material.fragmentShader.replace('* 26.0', '* 2.0');
    s.add(sky);
    const target = pmrem.fromScene(s, 0.02, 0.1, 1000);
    const env = target.texture;
    this.scene.environment = env;
    this.scene.environmentIntensity = this.look.environment;
    this.viewScene.environment = env;
    this.viewScene.environmentIntensity = 0.95;
    pmrem.dispose();
    sky.geometry.dispose();
    sky.material.dispose();
    this.skyLight?.dispose();
    this.skyLight = target;
  }
}
