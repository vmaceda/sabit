import { type Group, Vector3 } from 'three';
import { Cable } from '../player/ZipLineSystem';

const SHOT = 150;
const WIND = 0.16;

interface Line { cable: Cable; end: Vector3; t: number; state: 'in' | 'out' | 'taut' | 'back'; from: Vector3 }

/** The two harness lines of a fighter: shot from the hips, taut while they pull, whipped back when let go. */
export class SwingLines {
  private readonly lines: [Line, Line];

  constructor(group: Group) {
    const make = (): Line => ({ cable: new Cable(), end: new Vector3(), t: 0, state: 'in', from: new Vector3() });
    this.lines = [make(), make()];
    for (const l of this.lines) group.add(l.cable.mesh);
  }

  fire(ends: readonly [Vector3 | null, Vector3 | null]): void {
    this.lines.forEach((l, i) => {
      const end = ends[i as 0 | 1];
      if (!end) { if (l.state !== 'in') this.wind(l); return; }
      l.end.copy(end);
      l.t = 0;
      l.state = 'out';
    });
  }

  release(): void {
    for (const l of this.lines) if (l.state === 'out' || l.state === 'taut') this.wind(l);
  }

  private wind(l: Line): void {
    l.state = 'back';
    l.t = 0;
  }

  /** `start` gives each hip, `eye` is where it is seen from. */
  update(dt: number, start: (side: 0 | 1, out: Vector3) => Vector3, eye: Vector3, time: number): void {
    this.lines.forEach((l, i) => {
      l.t += dt;
      l.cable.mesh.visible = l.state !== 'in';
      if (l.state === 'in') return;
      start(i as 0 | 1, l.from);
      const tip = l.end.clone();
      let sag = 0.03;
      let wave = 0;
      if (l.state === 'out') {
        const k = Math.min(1, (l.t * SHOT) / Math.max(1, l.from.distanceTo(l.end)));
        tip.lerpVectors(l.from, l.end, k);
        wave = 0.22 * (1 - k * 0.5);
        if (k >= 1) { l.state = 'taut'; l.t = 0; }
      } else if (l.state === 'taut') wave = 0.16 * Math.exp(-l.t * 14);
      else {
        const k = l.t / WIND;
        if (k >= 1) { l.state = 'in'; l.cable.mesh.visible = false; return; }
        tip.lerpVectors(l.end, l.from, k);
        sag = 0.9 * (1 - k);
        wave = 0.4 * (1 - k);
      }
      l.cable.update(l.from, tip, eye, sag, wave, time);
    });
  }

  dispose(): void {
    for (const l of this.lines) l.cable.dispose();
  }
}
