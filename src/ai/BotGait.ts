import { BufferAttribute, BufferGeometry, Euler, type Group, type Object3D, Quaternion, SphereGeometry, Vector3 } from 'three';
import { angleDelta, clamp, damp, lerp } from '../core/math';

/** Joints a fighter is posed by. `pelvis` and the feet are cut from the trunk and shin meshes. */
export interface GaitNodes {
  torso: Group; head: Group; armL: Group; foreL: Group; armR: Group; foreR: Group; legL: Group; shinL: Group; legR: Group; shinR: Group;
}

export interface GaitPose {
  speed: number;
  /** Local-space movement, x right, z forward, in m/s. */
  strafe: number;
  forward: number;
  /** Rising (+) or falling (-), m/s. */
  climb: number;
  crouch: number;
  pitch: number;
  airborne: boolean;
  firing: number;
  /** 1 with the weapon up on somebody, 0 carrying it. */
  aim: number;
}

const { PI, sin, cos, abs, sqrt, min, max } = Math;
const V = (x = 0, y = 0, z = 0): Vector3 => new Vector3(x, y, z);
const smooth = (a: number, b: number, x: number): number => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };

const THIGH = 0.46;
/** Pivot of the ankle in the shin's space, and its height over the sole. */
export const ANKLE = V(0, -0.42, 0.045);
const SHIN = 0.422;
const SOLE = 0.09;
/** Ankle to the ball of the foot. */
const BALL = 0.15;
const HIP = 0.95;
/** The waist above the hips: here the trunk bends and twists. */
export const WAIST = 0.1;
const UPPER = 0.29;
const LOWER = 0.31;

const p0 = V(), p1 = V(), p2 = V(), p3 = V(), p4 = V(), p5 = V(), ax = V(), ay = V(), az = V();
const q0 = new Quaternion(), q1 = new Quaternion(), q2 = new Quaternion();
const e0 = new Euler(0, 0, 0, 'YXZ');
const turn = (q: Quaternion, x: number, y: number, z: number): Quaternion => q.setFromEuler(e0.set(x, y, z));

/** Orientation of a bone that runs along -y in direction `along`, hinged on `hinge`. */
function boneTurn(q: Quaternion, along: Vector3, hinge: Vector3): Quaternion {
  ay.copy(along).negate();
  az.crossVectors(hinge, ay).normalize();
  ax.crossVectors(ay, az);
  const [m11, m12, m13, m21, m22, m23, m31, m32, m33] = [ax.x, ay.x, az.x, ax.y, ay.y, az.y, ax.z, ay.z, az.z];
  const t = m11 + m22 + m33;
  if (t > 0) { const s = 0.5 / sqrt(t + 1); return q.set((m32 - m23) * s, (m13 - m31) * s, (m21 - m12) * s, 0.25 / s); }
  if (m11 > m22 && m11 > m33) { const s = 2 * sqrt(1 + m11 - m22 - m33); return q.set(0.25 * s, (m12 + m21) / s, (m13 + m31) / s, (m32 - m23) / s); }
  if (m22 > m33) { const s = 2 * sqrt(1 + m22 - m11 - m33); return q.set((m12 + m21) / s, 0.25 * s, (m23 + m32) / s, (m13 - m31) / s); }
  const s = 2 * sqrt(1 + m33 - m11 - m22);
  return q.set((m13 + m31) / s, (m23 + m32) / s, 0.25 * s, (m21 - m12) / s);
}

/**
 * Two bones from `from` towards `to`, bent towards `pole`. Writes both turns, in the space of the points.
 * `way` is 1 for a knee, -1 for an elbow: which side of the hinge the lower bone folds to.
 */
function limb(from: Vector3, to: Vector3, pole: Vector3, a: number, b: number, way: 1 | -1, upper: Quaternion, lower: Quaternion): void {
  const line = p3.subVectors(to, from);
  const d = clamp(line.length(), abs(a - b) + 0.02, (a + b) * 0.9985);
  line.normalize();
  const side = p4.copy(pole).addScaledVector(line, -pole.dot(line)).normalize();
  const u = (a * a - b * b + d * d) / (2 * d);
  const h = sqrt(max(0, a * a - u * u));
  const hinge = ax.crossVectors(line, side).multiplyScalar(way).clone();
  const first = p5.copy(line).multiplyScalar(u).addScaledVector(side, h).clone();
  const second = line.clone().multiplyScalar(d).sub(first).normalize();
  boneTurn(upper, first.normalize(), hinge);
  boneTurn(lower, second, hinge);
}

/** Keeps what lies above (`keep` 1) or below (-1) height `y`, cutting the triangles that cross it. */
function clip(g: BufferGeometry, y: number, keep: 1 | -1, inside: (x: number, z: number) => boolean, rest: boolean): BufferGeometry {
  const names = Object.keys(g.attributes);
  const attrs = names.map((n) => g.attributes[n]);
  const at = g.getAttribute('position');
  const index = g.getIndex();
  const n = index ? index.count : at.count;
  const out: number[][] = names.map(() => []);
  type Corner = number[][];
  const corner = (j: number): Corner => attrs.map((q) => Array.from({ length: q.itemSize }, (_, k) => q.getComponent(j, k)));
  const pos = names.indexOf('position');
  const over = (c: Corner): number => (c[pos][1] - y) * keep;
  const put = (c: Corner): void => c.forEach((vals, k) => out[k].push(...vals));
  for (let i = 0; i < n; i += 3) {
    const ids = [0, 1, 2].map((k) => (index ? index.getX(i + k) : i + k));
    const tri = ids.map(corner);
    if (!ids.every((j) => inside(at.getX(j), at.getZ(j)))) { if (rest) tri.forEach(put); continue; }
    const poly: Corner[] = [];
    for (let k = 0; k < 3; k++) {
      const p = tri[k], q = tri[(k + 1) % 3];
      const dp = over(p), dq = over(q);
      if (dp >= 0) poly.push(p);
      if (dp >= 0 !== dq >= 0) { const f = dp / (dp - dq); poly.push(p.map((vals, m) => vals.map((x, o) => x + (q[m][o] - x) * f))); }
    }
    for (let k = 2; k < poly.length; k++) { put(poly[0]); put(poly[k - 1]); put(poly[k]); }
  }
  const part = new BufferGeometry();
  names.forEach((name, k) => part.setAttribute(name, new BufferAttribute(new Float32Array(out[k]), attrs[k].itemSize)));
  return part;
}

/**
 * Cuts a part in two where it has to bend and the model has no joint. A band of `lap` metres stays on both sides,
 * so no gap opens. What is not `inside` (a cape, a pack) stays whole with the upper part.
 */
export function cut(g: BufferGeometry, at: number, lap: number, inside: (x: number, z: number) => boolean): { upper: BufferGeometry; lower: BufferGeometry } {
  return { upper: clip(g, at - lap, 1, inside, true), lower: clip(g, at + lap, -1, inside, false) };
}

/** A ball that fills a bent joint, in the colour the part has at `like`. */
export function filler(g: BufferGeometry, like: Vector3, r: number, squash = 1): BufferGeometry {
  const at = g.getAttribute('position');
  let best = 0, near = Infinity;
  for (let i = 0; i < at.count; i++) {
    const d = (at.getX(i) - like.x) ** 2 + (at.getY(i) - like.y) ** 2 + (at.getZ(i) - like.z) ** 2;
    if (d < near) { near = d; best = i; }
  }
  const ball = new SphereGeometry(r, 12, 9).scale(1, squash, 1).toNonIndexed();
  const out = new BufferGeometry();
  const count = ball.getAttribute('position').count;
  for (const name of Object.keys(g.attributes)) {
    const like = g.attributes[name];
    if (name === 'position' || name === 'normal') { out.setAttribute(name, ball.getAttribute(name)); continue; }
    const vals = new Float32Array(count * like.itemSize);
    for (let i = 0; i < vals.length; i++) vals[i] = like.getComponent(best, i % like.itemSize);
    out.setAttribute(name, new BufferAttribute(vals, like.itemSize));
  }
  return out;
}

interface Foot {
  /** Ankle, in the fighter's space. */
  at: Vector3;
  /** Heading of the toes, toes down (+) or up (-), and where the knee points. */
  yaw: number;
  pitch: number;
  pole: Vector3;
}

const foot = (): Foot => ({ at: V(), yaw: 0, pitch: 0, pole: V() });

/**
 * Moves a fighter the way a body moves: the feet stay where they are set down, the hips turn towards the way
 * they run while the chest and the weapon stay on the target, and the back and the neck share a look upwards.
 */
export class BotGait {
  private phase: number;
  private readonly breath: number;
  private time = 0;
  private flinch = 0;
  private readonly vel = V();
  private readonly push = V();
  private crouch = 0;
  private air = 0;
  private pitch = 0;
  private aim = 0;
  private legs = 0;
  private back = false;
  private land = 0;
  private wasAir = false;
  /** The way the feet stand in the world, and the step that turns them. */
  private stand: number | null = null;
  private step = 1;
  private readonly feet: [Foot, Foot] = [foot(), foot()];

  constructor(private readonly root: Object3D, private readonly n: GaitNodes, private readonly pelvis: Object3D, private readonly toes: [Object3D, Object3D], private readonly weapon: Object3D, private readonly hold: { grip: Vector3; fore: Vector3; butt: number }, seed: number) {
    this.phase = seed % 1;
    this.breath = seed * 7;
  }

  hit(): void {
    this.flinch = 1;
  }

  animate(dt: number, pose: GaitPose): void {
    const { n } = this;
    this.time += dt;
    const t = this.time + this.breath;
    this.crouch = damp(this.crouch, pose.crouch, 8, dt);
    this.air = damp(this.air, pose.airborne ? 1 : 0, pose.airborne ? 7 : 11, dt);
    this.pitch = damp(this.pitch, pose.pitch, 11, dt);
    this.aim = damp(this.aim, pose.aim, pose.aim > this.aim ? 9 : 3.5, dt);
    this.flinch = max(0, this.flinch - dt * 4.5);
    if (this.wasAir && !pose.airborne) this.land = 1;
    this.wasAir = pose.airborne;
    this.land = max(0, this.land - dt * 3);
    const { crouch, air, pitch, aim } = this;

    // Where the body is going, and how hard it pushes to get there.
    const was = p0.copy(this.vel);
    this.vel.x = damp(this.vel.x, pose.strafe, 14, dt);
    this.vel.z = damp(this.vel.z, -pose.forward, 14, dt);
    if (dt > 0) {
      this.push.x = damp(this.push.x, clamp((this.vel.x - was.x) / dt, -14, 14), 7, dt);
      this.push.z = damp(this.push.z, clamp((this.vel.z - was.z) / dt, -14, 14), 7, dt);
    }
    const speed = Math.hypot(this.vel.x, this.vel.z);
    const move = smooth(0.25, 1.1, speed) * (1 - air);
    const run = smooth(1.8, 4.6, speed);
    const dx = speed > 0.05 ? this.vel.x / speed : 0;
    const dz = speed > 0.05 ? this.vel.z / speed : -1;

    // The legs face the way they run, or away from it when that is nearer: nobody runs with the hips at right angles to the feet.
    const heading = Math.atan2(-dx, -dz);
    if (speed > 0.4) this.back = abs(heading) > (this.back ? 1.65 : 1.95);
    const way = this.back ? heading - Math.sign(heading) * PI : heading;
    this.legs = damp(this.legs, speed > 0.4 ? way : 0, 8, dt);
    const offAxis = smooth(0.3, 1.4, abs(this.legs));
    const slow = 1 - 0.3 * offAxis - (this.back ? 0.22 : 0);

    // Steps.
    const cycle = (0.86 + 0.44 * min(speed, 7)) * slow * (1 - 0.25 * crouch);
    const duty = lerp(0.62, 0.33, run);
    this.phase = (this.phase + (speed * dt) / cycle) % 1;
    const reach = cycle * duty;
    const beat = 4 * PI * (this.phase - duty / 2);
    const stride = cos(2 * PI * (this.phase - 0.02));                      // +1 with the left foot out in front

    // Standing still, the feet stay put while the shoulders turn, until it takes a step.
    const yaw = this.root.rotation.y;
    if (this.stand === null || move > 0.5 || air > 0.5) { this.stand = yaw; this.step = 1; }
    let twist = angleDelta(yaw, this.stand);
    if (this.step >= 1 && abs(twist) > 0.62) this.step = 0;
    if (this.step < 1) {
      this.step = min(1, this.step + dt / 0.42);
      if (this.step >= 1) this.stand = yaw;
      twist = this.step >= 1 ? 0 : clamp(twist, -1.5, 1.5);
    }
    const stepped = [smooth(0, 0.5, this.step), smooth(0.5, 1, this.step)];
    const still = 1 - move;

    // Hips.
    const kneel = crouch * still;
    const legYaw = clamp(this.legs * 0.72, -1.2, 1.2) * move;
    const hipYaw = clamp(this.legs * 0.46, -0.72, 0.72) * move + (0.09 + 0.03 * run) * -stride * move * (this.back ? -1 : 1) + twist * 0.55 * still * (1 - 0.9 * min(1, this.step % 1));
    const lean = (0.03 + 0.15 * run) * (this.back ? 0.35 : 1) * move;
    const airLean = 0.05 * air;
    const lx = clamp(dx * lean + this.push.x * 0.014 + this.vel.x * airLean, -0.42, 0.42);
    const lz = clamp(dz * lean + this.push.z * 0.014 + this.vel.z * airLean, -0.42, 0.42);
    const drop = 0.045 + 0.03 * run * move + 0.44 * kneel + 0.2 * crouch * move + 0.17 * sin(this.land * PI) * this.land;
    const hip = p1.set(
      lerp(0.012 * sin(t * 0.7) * still, 0.024 * -stride * (1 - run), move),
      HIP - drop + lerp(0.018, -0.036, run) * cos(beat) * move,
      -0.09 * pitch * (1 - air) - lz * 0.12,
    );
    const hipTurn = turn(q0, lz * 0.55 - 0.05 * crouch + pitch * 0.05, hipYaw, -lx * 0.55 + 0.045 * stride * (1 - 0.5 * run) * move);

    // The chest stays on the target. It leans with the run, bends a little with the look, and turns against the hips.
    const chestYaw = -0.2 * aim - 0.06 + hipYaw * 0.2 + 0.1 * stride * run * move * (1 - 0.6 * aim);
    const chestTurn = turn(
      q1,
      lz * 1.05 + pitch * lerp(0.3, 0.2, run * move) - 0.17 * kneel - 0.05 - 0.06 * aim * (1 - max(0, pitch)) + 0.013 * sin(t * 1.7) + this.flinch * 0.24 + pose.firing * 0.022,
      chestYaw,
      -lx * 0.95 - 0.02 * stride * move + this.flinch * 0.08,
    );
    const waist = p2.set(0, WAIST, 0).applyQuaternion(hipTurn).add(hip);
    n.torso.quaternion.copy(chestTurn);
    n.torso.position.copy(waist).sub(p3.set(0, WAIST, 0).applyQuaternion(chestTurn));
    const chestInv = chestTurn.clone().invert();
    const trunk = n.torso.position;
    const local = (out: Vector3): Vector3 => out.sub(trunk).applyQuaternion(chestInv);
    this.pelvis.quaternion.copy(chestInv).multiply(hipTurn);
    local(this.pelvis.position.copy(hip));

    // Feet.
    const heel = abs(cos(legYaw - way));
    for (const i of [0, 1] as const) {
      const side = i ? 1 : -1;
      const f = this.feet[i];
      const c = (this.phase + i * 0.5) % 1;
      let along: number;
      let up = 0;
      let toe: number;
      if (c < duty) {
        const s = c / duty;
        along = lerp(0.46, -0.54, s) * reach;
        toe = -0.24 * (1 - smooth(0, 0.22, s)) * (this.back ? -0.8 : 1) + (this.back ? 0.1 : 0.72) * smooth(0.55, 1, s);
      } else {
        const s = (c - duty) / (1 - duty);
        along = lerp(-0.54, 0.46, 0.5 - 0.5 * cos(PI * s)) * reach;
        up = lerp(0.075, this.back ? 0.17 : 0.36, run) * (1 - 0.42 * offAxis) * sin(PI * s ** 0.78);
        toe = lerp(this.back ? 0.1 : 0.72, this.back ? 0.2 : -0.24, smooth(0.1, 0.9, s));
      }
      toe *= heel;
      const wide = lerp(0.1, 0.055, run) + 0.03 * offAxis;
      const hc = cos(hipYaw), hs = sin(hipYaw);
      // Moving: along the path, a hand's width to each side of it.
      const mx = side * wide * hc + dx * along;
      const mz = -side * wide * hs + dz * along;
      // Standing: left foot forward, knees soft. Kneeling: right knee on the ground.
      let sx = side * (0.135 + 0.02 * kneel);
      let sz = lerp(i ? 0.13 : -0.13, i ? 0.43 : -0.3, kneel);
      const a = twist * (this.step < 1 ? 1 - stepped[i] : 1);
      const lift = this.step < 1 ? 0.07 * sin(PI * clamp(this.step * 2 - i, 0, 1)) : 0;
      [sx, sz] = [sx * cos(a) + sz * sin(a), -sx * sin(a) + sz * cos(a)];
      f.yaw = lerp(a - side * (0.16 + (i ? 0.2 : 0)) * (1 - kneel), legYaw - side * 0.06, move);
      f.pitch = lerp(i ? 1.15 * kneel : 0, toe, move);
      // Rolling over the ball of the foot lifts the ankle.
      const roll = max(0, f.pitch);
      const rise = SOLE * cos(roll) + BALL * sin(roll) - 0.04 * max(0, -f.pitch);
      const fwd = BALL * (1 - cos(roll)) + SOLE * sin(roll);
      f.at.set(lerp(sx, mx, move) - sin(f.yaw) * fwd * move, rise + lerp(lift, up, move), lerp(sz, mz, move) - cos(f.yaw) * fwd * move);
      f.pole.set(-sin(f.yaw) + side * 0.12, 0.08 - (i ? 0.9 : 0) * kneel, -cos(f.yaw));

      if (air > 0.002) {
        // Hanging: the legs trail behind the way it flies, one bent more than the other.
        const sway = sin(t * 1.9 + i * 2.1) * 0.035;
        const hang = p4.set(side * 0.12, hip.y - (i ? 0.64 : 0.8) + clamp(-pose.climb * 0.02, -0.04, 0.16), (i ? 0.2 : 0.06) + sway);
        hang.x -= clamp(this.vel.x * 0.03, -0.32, 0.32);
        hang.z -= clamp(this.vel.z * 0.03, -0.2, 0.34);
        f.at.lerp(hang, air);
        f.yaw = lerp(f.yaw, -side * 0.12, air);
        f.pitch = lerp(f.pitch, 0.55, air);
        f.pole.lerp(p5.set(side * 0.15, 0.1, -1), air);
      }

      const joint = p4.set(side * 0.11, 0.02, 0).applyQuaternion(hipTurn).add(hip).clone();
      const target = f.at.clone();
      const thigh = new Quaternion(), shin = new Quaternion();
      limb(joint, target, f.pole, THIGH, SHIN, 1, thigh, shin);
      const [leg, low] = i ? [n.legR, n.shinR] : [n.legL, n.shinL];
      leg.quaternion.copy(chestInv).multiply(thigh);
      local(leg.position.copy(joint));
      low.quaternion.copy(thigh).invert().multiply(shin);
      this.toes[i].quaternion.copy(shin).invert().multiply(turn(q2, -f.pitch, f.yaw, 0));
    }

    // The weapon: butt in the shoulder and barrel on the target, or carried across the chest.
    const carry = 1 - aim;
    const kick = pose.firing * 0.03;
    const gun = turn(q2, lerp(-0.62 + 0.1 * run, pitch + 0.004 * sin(t * 1.3), aim) + pose.firing * 0.012, (0.75 - 0.15 * run) * carry + 0.004 * sin(t * 0.9) + 0.05 * stride * run * move * carry, 0.25 * carry).clone();
    const pocket = p4.set(lerp(0.17, 0.125, aim), lerp(0.4, 0.515, aim) + 0.012 * sin(beat) * run * move, lerp(-0.13, -0.1, aim)).applyQuaternion(chestTurn).add(trunk);
    const grip = pocket.clone().add(p5.set(0, 0, -this.hold.butt + kick).applyQuaternion(gun));
    grip.y += 0.02 * aim;
    this.weapon.quaternion.copy(chestInv).multiply(gun);
    this.weapon.position.copy(grip);
    local(this.weapon.position);

    for (const i of [0, 1] as const) {
      const side = i ? 1 : -1;
      const shoulder = V(side * 0.25, 0.48, 0).applyQuaternion(chestTurn).add(trunk);
      const hand = (i ? this.hold.grip : this.hold.fore).clone().applyQuaternion(gun).add(grip);
      const pole = V(side * (i ? 0.75 : 0.45), -1, i ? 0.35 : 0.1).applyQuaternion(chestTurn);
      const upper = new Quaternion(), lower = new Quaternion();
      limb(shoulder, hand, pole, UPPER, LOWER, -1, upper, lower);
      const [arm, fore] = i ? [n.armR, n.foreR] : [n.armL, n.foreL];
      arm.quaternion.copy(chestInv).multiply(upper);
      fore.quaternion.copy(upper).invert().multiply(lower).multiply(turn(q2, 0, i ? -0.45 : 0.5, 0));
    }

    // Eyes on the target, cheek on the stock. The neck does what the back leaves over.
    const look = lerp(clamp(pitch, -0.5, 0.35), pitch * 0.94, aim);
    n.head.quaternion.copy(chestInv).multiply(turn(q2, look - 0.09 * aim + this.flinch * 0.15, 0.05 * sin(t * 0.43) * carry, -0.11 * aim - lx * 0.3));
  }
}
