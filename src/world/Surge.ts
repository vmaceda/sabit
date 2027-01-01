/** What the water reads of a solid of the map. */
export interface Block {
  center: { x: number; y: number; z: number };
  half: { x: number; y: number; z: number };
  rotation: { x: number; y: number; z: number; w: number };
  round: boolean;
  collider?: { isEnabled(): boolean };
}

/** Cells along one side, a metre each. */
export const CELLS = 180;
const HALF = CELLS / 2;
const G = 9.8;
/** The fastest water gets, metres per second. */
const TOP = 10;
/** Thinner than this it is only a wet floor. */
export const FILM = 0.02;

/**
 * Loose water on the floor of a map. Every cell holds so many metres of it, and it runs down its own slope
 * from cell to cell, round whatever stands in the way: nothing is made or lost but what goes down the drains.
 */
export class Surge {
  readonly depth = new Float32Array(CELLS * CELLS);
  /** Speed across the west side of a cell, and across its north side. */
  private readonly east = new Float32Array((CELLS + 1) * CELLS);
  private readonly south = new Float32Array(CELLS * (CELLS + 1));
  private readonly share = new Float32Array(CELLS * CELLS);
  readonly wall = new Uint8Array(CELLS * CELLS);
  /** Metres that go down the drains each second. */
  sink = 0.006;
  /** The cells that may be wet: lowest and highest column, lowest and highest row. */
  box: [number, number, number, number] | null = null;

  cell(x: number, z: number): number {
    const i = Math.floor(x + HALF);
    const j = Math.floor(z + HALF);
    return i < 0 || j < 0 || i >= CELLS || j >= CELLS ? -1 : j * CELLS + i;
  }

  /** Learns where water cannot go. */
  survey(solids: Iterable<Block>): void {
    const { wall } = this;
    wall.fill(0);
    for (let i = 0; i < CELLS; i++) wall[i] = wall[(CELLS - 1) * CELLS + i] = wall[i * CELLS] = wall[i * CELLS + CELLS - 1] = 1;
    for (const s of solids) {
      const { rotation: q, center: c, half: h } = s;
      // Slopes and roofs: water gets under them.
      if (Math.abs(q.x) > 0.02 || Math.abs(q.z) > 0.02) continue;
      if (c.y - h.y > 0.35 || c.y + h.y < 0.6 || s.collider?.isEnabled() === false) continue;
      const [hx, hz] = [Math.max(h.x, 0.5), Math.max(h.z, 0.5)];
      // A post is no dam.
      if (Math.max(h.x, h.z) < 0.35) continue;
      const cos = 1 - 2 * q.y * q.y;
      const sin = 2 * q.w * q.y;
      const r = s.round ? hx : Math.hypot(hx, hz);
      for (let j = Math.max(0, Math.floor(c.z - r + HALF)); j <= Math.min(CELLS - 1, Math.floor(c.z + r + HALF)); j++) {
        for (let i = Math.max(0, Math.floor(c.x - r + HALF)); i <= Math.min(CELLS - 1, Math.floor(c.x + r + HALF)); i++) {
          const dx = i + 0.5 - HALF - c.x;
          const dz = j + 0.5 - HALF - c.z;
          const inside = s.round ? dx * dx + dz * dz < hx * hx : Math.abs(dx * cos - dz * sin) <= hx + 1e-4 && Math.abs(dx * sin + dz * cos) <= hz + 1e-4;
          if (inside) wall[j * CELLS + i] = 1;
        }
      }
    }
  }

  /** Adds `metres` of water to a cell, already moving. */
  pour(x: number, z: number, metres: number, vx = 0, vz = 0): boolean {
    const c = this.cell(x, z);
    if (c < 0 || this.wall[c]) return false;
    const i = c % CELLS;
    const j = (c - i) / CELLS;
    this.depth[c] = (this.depth[c] as number) + metres;
    const e = j * (CELLS + 1) + i;
    if (vx) { this.east[e] = vx; this.east[e + 1] = vx; }
    if (vz) { this.south[c] = vz; this.south[c + CELLS] = vz; }
    const b = this.box;
    this.box = b ? [Math.min(b[0], i), Math.max(b[1], i), Math.min(b[2], j), Math.max(b[3], j)] : [i, i, j, j];
    return true;
  }

  step(dt: number): void {
    if (!this.box || dt <= 0) return;
    for (let left = Math.min(dt, 0.1); left > 1e-5; left -= 1 / 60) this.advance(Math.min(left, 1 / 60));
  }

  private advance(dt: number): void {
    const { depth, east, south, wall, share } = this;
    const b = this.box as [number, number, number, number];
    const [i0, i1, j0, j1] = [Math.max(1, b[0] - 1), Math.min(CELLS - 2, b[1] + 1), Math.max(1, b[2] - 1), Math.min(CELLS - 2, b[3] + 1)];
    const speed = (v: number, a: number, c: number): number => {
      const [ha, hc] = [depth[a] as number, depth[c] as number];
      if (wall[a] || wall[c] || (ha < 1e-4 && hc < 1e-4)) return 0;
      let u = v + dt * G * (ha - hc);
      const h = Math.max(u > 0 ? ha : hc, 0.04);
      // The floor holds thin water back.
      u /= 1 + dt * (0.12 + 0.012 * Math.abs(u) / h);
      return u > TOP ? TOP : u < -TOP ? -TOP : u;
    };
    for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1 + 1; i++) {
      const e = j * (CELLS + 1) + i;
      const c = j * CELLS + i;
      east[e] = speed(east[e] as number, c - 1, c);
    }
    for (let j = j0; j <= j1 + 1; j++) for (let i = i0; i <= i1; i++) {
      const c = j * CELLS + i;
      south[c] = speed(south[c] as number, c - CELLS, c);
    }
    // A cell cannot give more than it has.
    for (let j = j0 - 1; j <= j1 + 1; j++) for (let i = i0 - 1; i <= i1 + 1; i++) {
      const c = j * CELLS + i;
      const e = j * (CELLS + 1) + i;
      const out = (Math.max(0, east[e + 1] as number) + Math.max(0, -(east[e] as number)) + Math.max(0, south[c + CELLS] as number) + Math.max(0, -(south[c] as number))) * dt;
      share[c] = (depth[c] as number) * (out > 1 ? 1 / out : 1) * dt;
    }
    const through = (v: number, a: number, c: number): number => v * ((v > 0 ? share[a] : share[c]) as number);
    let [x0, x1, z0, z1] = [CELLS, -1, CELLS, -1];
    for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) {
      const c = j * CELLS + i;
      if (wall[c]) continue;
      const e = j * (CELLS + 1) + i;
      const h = (depth[c] as number) + through(east[e] as number, c - 1, c) - through(east[e + 1] as number, c, c + 1) + through(south[c] as number, c - CELLS, c) - through(south[c + CELLS] as number, c, c + CELLS) - this.sink * Math.min(1, 0.12 + (depth[c] as number) * 4) * dt;
      depth[c] = h > 0 ? h : 0;
      if (h > 1e-3) { if (i < x0) x0 = i; if (i > x1) x1 = i; if (j < z0) z0 = j; if (j > z1) z1 = j; }
    }
    if (x1 < 0) { this.clear(); return; }
    this.box = [x0, x1, z0, z1];
  }

  /** How deep it is at a place and where it runs. */
  at(x: number, z: number): { depth: number; x: number; z: number } {
    const c = this.cell(x, z);
    if (c < 0 || !this.box || this.wall[c]) return { depth: 0, x: 0, z: 0 };
    const i = c % CELLS;
    const e = ((c - i) / CELLS) * (CELLS + 1) + i;
    return { depth: this.depth[c] as number, x: ((this.east[e] as number) + (this.east[e + 1] as number)) / 2, z: ((this.south[c] as number) + (this.south[c + CELLS] as number)) / 2 };
  }

  get volume(): number {
    let v = 0;
    for (const d of this.depth) v += d;
    return v;
  }

  clear(): void {
    this.depth.fill(0);
    this.east.fill(0);
    this.south.fill(0);
    this.box = null;
  }
}
