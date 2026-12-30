import { Vector3 } from 'three';

export interface Footprint {
  minX: number;
  maxX: number;
  minZ: number;
  maxZ: number;
}

const CELL = 2;
const N = 80;
const HALF = (CELL * N) / 2;
const SQRT2 = Math.SQRT2;

/** Street-level walkability grid with A*. */
export class NavGrid {
  private readonly blocked = new Uint8Array(N * N);
  private readonly g = new Float32Array(N * N);
  private readonly from = new Int32Array(N * N);
  private readonly stamp = new Int32Array(N * N);
  private readonly closed = new Int32Array(N * N);
  private run = 0;

  block(f: Footprint, margin = 0.55): void {
    for (let z = 0; z < N; z++) {
      for (let x = 0; x < N; x++) {
        const wx = (x + 0.5) * CELL - HALF;
        const wz = (z + 0.5) * CELL - HALF;
        if (wx > f.minX - margin && wx < f.maxX + margin && wz > f.minZ - margin && wz < f.maxZ + margin) this.blocked[z * N + x] = 1;
      }
    }
  }

  private cell(x: number, z: number): number {
    const cx = Math.max(0, Math.min(N - 1, Math.floor((x + HALF) / CELL)));
    const cz = Math.max(0, Math.min(N - 1, Math.floor((z + HALF) / CELL)));
    return cz * N + cx;
  }

  walkable(x: number, z: number): boolean {
    if (Math.abs(x) >= HALF || Math.abs(z) >= HALF) return false;
    return this.blocked[this.cell(x, z)] === 0;
  }

  /** Middle of every open cell that can be walked to from most of the street. */
  open(): Vector3[] {
    const seen = new Uint8Array(N * N);
    let best: number[] = [];
    for (let i = 0; i < N * N; i++) {
      if (seen[i] || this.blocked[i]) continue;
      const area = [i];
      seen[i] = 1;
      for (let k = 0; k < area.length; k++) {
        const c = area[k] as number;
        const x = c % N;
        for (const n of [x > 0 ? c - 1 : -1, x < N - 1 ? c + 1 : -1, c - N, c + N]) {
          if (n < 0 || n >= N * N || seen[n] || this.blocked[n]) continue;
          seen[n] = 1;
          area.push(n);
        }
      }
      if (area.length > best.length) best = area;
    }
    return best.map((i) => new Vector3(((i % N) + 0.5) * CELL - HALF, 0.2, (Math.floor(i / N) + 0.5) * CELL - HALF));
  }

  /** Closes pockets of at most `small` cells that cannot be walked to from `from`, and counts the cells in larger ones. */
  seal(from: Vector3, small: number): number {
    const start = this.nearest(from.x, from.z);
    if (!start) return N * N;
    const seen = new Uint8Array(N * N);
    const flood = (first: number): number[] => {
      const area = [first];
      seen[first] = 1;
      for (let k = 0; k < area.length; k++) {
        const c = area[k] as number;
        const x = c % N;
        for (const n of [x > 0 ? c - 1 : -1, x < N - 1 ? c + 1 : -1, c - N, c + N]) {
          if (n < 0 || n >= N * N || seen[n] || this.blocked[n]) continue;
          seen[n] = 1;
          area.push(n);
        }
      }
      return area;
    };
    flood(this.cell(start.x, start.z));
    let lost = 0;
    for (let i = 0; i < N * N; i++) {
      if (seen[i] || this.blocked[i]) continue;
      const area = flood(i);
      if (area.length > small) lost += area.length;
      else for (const c of area) this.blocked[c] = 1;
    }
    return lost;
  }

  /** Nearest open cell centre, searched in growing rings. */
  nearest(x: number, z: number): Vector3 | null {
    const c = this.cell(x, z);
    const cx = c % N;
    const cz = Math.floor(c / N);
    for (let r = 0; r < 20; r++) {
      let best: Vector3 | null = null;
      let bestD = Infinity;
      for (let dz = -r; dz <= r; dz++) {
        for (let dx = -r; dx <= r; dx++) {
          if (Math.max(Math.abs(dx), Math.abs(dz)) !== r) continue;
          const nx = cx + dx;
          const nz = cz + dz;
          if (nx < 0 || nz < 0 || nx >= N || nz >= N || this.blocked[nz * N + nx]) continue;
          const wx = (nx + 0.5) * CELL - HALF;
          const wz = (nz + 0.5) * CELL - HALF;
          const d = (wx - x) ** 2 + (wz - z) ** 2;
          if (d < bestD) { bestD = d; best = new Vector3(wx, 0, wz); }
        }
      }
      if (best) return best;
    }
    return null;
  }

  path(start: Vector3, goal: Vector3): Vector3[] {
    const s = this.nearest(start.x, start.z);
    const e = this.nearest(goal.x, goal.z);
    if (!s || !e) return [];
    const si = this.cell(s.x, s.z);
    const ei = this.cell(e.x, e.z);
    const ex = ei % N;
    const ez = Math.floor(ei / N);
    const run = ++this.run;
    const h = (i: number): number => {
      const dx = Math.abs((i % N) - ex);
      const dz = Math.abs(Math.floor(i / N) - ez);
      return Math.max(dx, dz) + (SQRT2 - 1) * Math.min(dx, dz);
    };
    // Binary heap of [priority, cell].
    const heap: [number, number][] = [[h(si), si]];
    this.g[si] = 0;
    this.stamp[si] = run;
    this.from[si] = -1;
    while (heap.length) {
      const top = heap[0] as [number, number];
      const last = heap.pop() as [number, number];
      if (heap.length) {
        heap[0] = last;
        let i = 0;
        for (;;) {
          const l = i * 2 + 1;
          const r = l + 1;
          let m = i;
          if (l < heap.length && (heap[l] as [number, number])[0] < (heap[m] as [number, number])[0]) m = l;
          if (r < heap.length && (heap[r] as [number, number])[0] < (heap[m] as [number, number])[0]) m = r;
          if (m === i) break;
          [heap[i], heap[m]] = [heap[m] as [number, number], heap[i] as [number, number]];
          i = m;
        }
      }
      const cur = top[1];
      if (cur === ei) break;
      if (this.closed[cur] === run) continue;
      this.closed[cur] = run;
      const cx = cur % N;
      const cz = Math.floor(cur / N);
      for (let dz = -1; dz <= 1; dz++) {
        for (let dx = -1; dx <= 1; dx++) {
          if (!dx && !dz) continue;
          const nx = cx + dx;
          const nz = cz + dz;
          if (nx < 0 || nz < 0 || nx >= N || nz >= N) continue;
          const ni = nz * N + nx;
          if (this.blocked[ni] || this.closed[ni] === run) continue;
          // No cutting corners through blocked cells.
          if (dx && dz && (this.blocked[cz * N + nx] || this.blocked[nz * N + cx])) continue;
          const cost = (this.g[cur] as number) + (dx && dz ? SQRT2 : 1);
          if (this.stamp[ni] === run && cost >= (this.g[ni] as number)) continue;
          this.stamp[ni] = run;
          this.g[ni] = cost;
          this.from[ni] = cur;
          heap.push([cost + h(ni), ni]);
          let i = heap.length - 1;
          while (i > 0) {
            const p = (i - 1) >> 1;
            if ((heap[p] as [number, number])[0] <= (heap[i] as [number, number])[0]) break;
            [heap[i], heap[p]] = [heap[p] as [number, number], heap[i] as [number, number]];
            i = p;
          }
        }
      }
    }
    if (this.stamp[ei] !== run) return [];
    const out: Vector3[] = [];
    for (let i = ei; i !== -1; i = this.from[i] as number) {
      out.push(new Vector3(((i % N) + 0.5) * CELL - HALF, 0, (Math.floor(i / N) + 0.5) * CELL - HALF));
    }
    out.reverse();
    // Drop collinear points so movement does not visibly snap to the grid.
    return out.filter((p, i) => {
      const a = out[i - 1];
      const b = out[i + 1];
      if (!a || !b) return true;
      return Math.abs((p.x - a.x) * (b.z - p.z) - (p.z - a.z) * (b.x - p.x)) > 1e-3;
    });
  }
}
