import { Vector4, type Material } from 'three';

/** Tanks that have lost water, and panes that have burst, all at once. */
export const DRAINED = 20;
const list = (n: number): Vector4[] => Array.from({ length: n }, () => new Vector4());

/** Two corners of every tank that is no longer full; w of the second is how high its water stands. And two corners of every hole in a pane. */
export const drain = {
  tanks: { value: list(DRAINED * 2) }, tankCount: { value: 0 },
  holes: { value: list(DRAINED * 2) }, holeCount: { value: 0 },
};

const HEAD = `uniform vec4 drainTanks[${DRAINED * 2}]; uniform int drainTankCount; uniform vec4 drainHoles[${DRAINED * 2}]; uniform int drainHoleCount; varying vec3 drainAt;
  bool drained(vec4 a, vec4 b) { return all(greaterThan(drainAt, a.xyz)) && all(lessThan(drainAt, b.xyz)); }
`;
/** Fish and the water itself end at the surface. */
const WET = `for (int i = 0; i < drainTankCount; i++) if (drained(drainTanks[i * 2], drainTanks[i * 2 + 1]) && drainAt.y > drainTanks[i * 2 + 1].w) discard;`;
/** A pane breaks off along teeth. */
const PANE = `for (int i = 0; i < drainHoleCount; i++) {
    vec4 a = drainHoles[i * 2], b = drainHoles[i * 2 + 1];
    if (!drained(a, b)) continue;
    vec3 rim = min(drainAt - a.xyz, b.xyz - drainAt);
    vec3 wide = b.xyz - a.xyz;
    float along = wide.x > wide.z ? drainAt.x : drainAt.z, side = wide.x > wide.z ? rim.x : rim.z;
    float teeth = 0.06 + 0.34 * abs(fract(along * 0.83 + 0.2 * sin(along * 5.0)) - 0.5) * 2.0;
    float teeth2 = 0.06 + 0.34 * abs(fract(drainAt.y * 0.71 + 0.3 * sin(drainAt.y * 4.0)) - 0.5) * 2.0;
    if (rim.y > teeth && side > teeth2) discard;
  }`;
/** What is left above the surface: the dark, dripping walls of an empty tank. */
const ROOM = `for (int i = 0; i < drainTankCount; i++) {
    vec4 b = drainTanks[i * 2 + 1];
    if (drained(drainTanks[i * 2], b) && drainAt.y > b.w) {
      float line = smoothstep(0.05, 0.0, drainAt.y - b.w);
      gl_FragColor.rgb = gl_FragColor.rgb * (0.1 - 0.03 * smoothstep(0.0, 2.0, drainAt.y - b.w)) + line * vec3(0.25, 0.42, 0.5);
    }
  }`;

/** Lets a material know which tanks have run dry. */
export function drains<T extends Material>(m: T, kind: 'wet' | 'pane' | 'room'): T {
  const patch = (shader: { uniforms: Record<string, unknown>; vertexShader: string; fragmentShader: string }): void => {
    Object.assign(shader.uniforms, { drainTanks: drain.tanks, drainTankCount: drain.tankCount, drainHoles: drain.holes, drainHoleCount: drain.holeCount });
    shader.vertexShader = shader.vertexShader.replace('void main() {', 'varying vec3 drainAt;\nvoid main() {')
      .replace('#include <project_vertex>', '#include <project_vertex>\n  drainAt = (mvPosition.xyz - viewMatrix[3].xyz) * mat3(viewMatrix);');
    shader.fragmentShader = shader.fragmentShader.replace('void main() {', `${HEAD}void main() {\n  ${kind === 'wet' ? WET : kind === 'pane' ? PANE : ''}`);
    if (kind === 'room') shader.fragmentShader = shader.fragmentShader.replace('#include <opaque_fragment>', `#include <opaque_fragment>\n  ${ROOM}`);
  };
  if ((m as Material & { isMeshStandardMaterial?: boolean }).isMeshStandardMaterial) {
    const before = m.userData.shaderPatch as Material['onBeforeCompile'] | undefined;
    m.userData.shaderPatch = ((shader, renderer) => { before?.(shader, renderer); patch(shader); }) as Material['onBeforeCompile'];
  } else {
    m.onBeforeCompile = patch as Material['onBeforeCompile'];
    m.customProgramCacheKey = () => `drain-${kind}`;
  }
  return m;
}
