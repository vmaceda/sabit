import {
  BufferGeometry, CanvasTexture, Color, CylinderGeometry, Euler, ExtrudeGeometry, Float32BufferAttribute, type Group, LatheGeometry,
  Matrix4, Mesh, MeshPhysicalMaterial, Path, PlaneGeometry, Shape, SphereGeometry, SRGBColorSpace, TorusGeometry, Vector2, Vector3,
} from 'three';
import { mergeGeometries, toCreasedNormals } from 'three/addons/utils/BufferGeometryUtils.js';
import type { Batcher } from './Batcher';
import type { DestructionSystem } from './DestructionSystem';
import { boxPoly } from './Fracture';
import type { MaterialLibrary } from './MaterialLibrary';
import { CHROME, DARK, LATHE_BACK, LATHE_FWD, type P2, type P3, fitText, lettering, loft, roundRect, roundedPath, star, vehicleKit } from './VehicleKit';

export interface JeepneyStyle {
  /** Body colour, trim colour and stripe accent. */
  main: string;
  trim: string;
  accent: string;
  seat: string;
  route: string;
  via: string;
  /** Painted across the flank. */
  name: string;
  plate: string;
  horses: 1 | 2 | 3;
}

interface Context {
  batch: Batcher;
  group: Group;
  destruction: DestructionSystem;
  mats: MaterialLibrary;
  /** Collider in the batcher's current frame. */
  solid(x: number, y: number, z: number, w: number, h: number, d: number): void;
}

const FLANK = { width: 3.84, height: 0.78, y: 1.18, z: 0.99 };

// -------------------------------------------------------------------- artwork

const ATLAS_W = 2048;
const ATLAS_H = 1024;
/** Pixel rectangles in the livery atlas: x, y, width, height. */
const ART = {
  flank: [0, 0, 2048, 416],
  fascia: [0, 420, 2048, 104],
  board: [0, 530, 1200, 226],
  rear: [1210, 530, 838, 226],
  plate: [0, 764, 400, 200],
  flap: [410, 764, 240, 250],
  bonnet: [660, 764, 640, 160],
  blessing: [1310, 764, 738, 130],
} as const satisfies Record<string, readonly [number, number, number, number]>;

/** Airbrushed sunset over a volcano and a bay, in an oval cartouche. */
function scene(g: CanvasRenderingContext2D, cx: number, cy: number, rx: number, ry: number): void {
  g.save();
  g.beginPath();
  g.ellipse(cx, cy, rx, ry, 0, 0, Math.PI * 2);
  g.clip();
  const sky = g.createLinearGradient(0, cy - ry, 0, cy + ry);
  sky.addColorStop(0, '#2b1f63');
  sky.addColorStop(0.35, '#d9485f');
  sky.addColorStop(0.6, '#ffb347');
  sky.addColorStop(0.61, '#1f6f9a');
  sky.addColorStop(1, '#0b2c4d');
  g.fillStyle = sky;
  g.fillRect(cx - rx, cy - ry, rx * 2, ry * 2);
  const sun = g.createRadialGradient(cx + rx * 0.4, cy + ry * 0.02, 4, cx + rx * 0.4, cy + ry * 0.02, ry * 0.75);
  sun.addColorStop(0, '#fffbe0');
  sun.addColorStop(0.25, 'rgba(255,226,120,.9)');
  sun.addColorStop(1, 'rgba(255,180,80,0)');
  g.fillStyle = sun;
  g.fillRect(cx - rx, cy - ry, rx * 2, ry * 1.2);
  const horizon = cy + ry * 0.22;
  g.beginPath();
  g.moveTo(cx - rx, horizon);
  g.quadraticCurveTo(cx - rx * 0.42, cy + ry * 0.05, cx - rx * 0.26, cy - ry * 0.6);
  g.lineTo(cx - rx * 0.16, cy - ry * 0.6);
  g.quadraticCurveTo(cx, cy + ry * 0.05, cx + rx * 0.45, horizon);
  g.closePath();
  const rock = g.createLinearGradient(cx - rx, 0, cx + rx * 0.4, 0);
  rock.addColorStop(0, '#1c2547');
  rock.addColorStop(0.55, '#4d4470');
  rock.addColorStop(1, '#a0566a');
  g.fillStyle = rock;
  g.fill();
  g.fillStyle = 'rgba(255,225,200,.35)';
  g.beginPath();
  g.ellipse(cx - rx * 0.05, cy - ry * 0.72, rx * 0.24, ry * 0.09, -0.2, 0, Math.PI * 2);
  g.fill();
  for (let i = 0; i < 16; i++) {
    g.fillStyle = `rgba(255,214,140,${0.5 - i * 0.026})`;
    const w = rx * (0.34 - i * 0.014) * (i % 2 ? 0.7 : 1);
    g.fillRect(cx + rx * 0.4 - w / 2, horizon + 5 + i * 7, w, 2.5);
  }
  // Coconut palm in silhouette.
  g.strokeStyle = '#0d1220';
  g.lineCap = 'round';
  g.lineWidth = 9;
  g.beginPath();
  g.moveTo(cx - rx * 0.62, cy + ry);
  g.quadraticCurveTo(cx - rx * 0.68, cy + ry * 0.2, cx - rx * 0.54, cy - ry * 0.3);
  g.stroke();
  g.lineWidth = 6;
  for (let i = 0; i < 8; i++) {
    const a = -Math.PI * 0.98 + (i / 7) * Math.PI * 1.02;
    const tx = cx - rx * 0.54 + Math.cos(a) * rx * 0.28;
    const ty = cy - ry * 0.3 + Math.sin(a) * ry * 0.26 + ry * 0.22;
    g.beginPath();
    g.moveTo(cx - rx * 0.54, cy - ry * 0.3);
    g.quadraticCurveTo((cx - rx * 0.54 + tx) / 2, cy - ry * 0.52, tx, ty);
    g.stroke();
  }
  g.restore();
  g.lineWidth = 12;
  g.strokeStyle = '#3a2a10';
  g.beginPath();
  g.ellipse(cx, cy, rx, ry, 0, 0, Math.PI * 2);
  g.stroke();
  g.lineWidth = 6;
  g.strokeStyle = '#ffe08a';
  g.stroke();
}

function flankArt(g: CanvasRenderingContext2D, st: JeepneyStyle): void {
  const [, , W, H] = ART.flank;
  const base = new Color(st.main);
  const css = (k: number): string => `#${base.clone().multiplyScalar(k).getHexString()}`;
  const grad = g.createLinearGradient(0, 0, 0, H);
  grad.addColorStop(0, css(1.12));
  grad.addColorStop(0.6, css(1));
  grad.addColorStop(1, css(0.62));
  g.fillStyle = grad;
  g.fillRect(0, 0, W, H);
  // Sunburst behind the lettering.
  g.save();
  g.globalAlpha = 0.2;
  g.fillStyle = st.trim;
  for (let i = 0; i < 28; i += 2) {
    const a = (i / 28) * Math.PI * 2;
    g.beginPath();
    g.moveTo(1310, H * 0.5);
    g.lineTo(1310 + Math.cos(a) * 1500, H * 0.5 + Math.sin(a) * 1500);
    g.lineTo(1310 + Math.cos(a + 0.224) * 1500, H * 0.5 + Math.sin(a + 0.224) * 1500);
    g.fill();
  }
  g.restore();
  // Swooping speed stripes.
  const stripes: [string, number, number][] = [[st.trim, 0, 40], ['#fff4d6', 44, 9], [st.accent, 60, 24], ['#14100c', 90, 6]];
  for (const [color, off, w] of stripes) {
    g.strokeStyle = color;
    g.lineWidth = w;
    g.beginPath();
    g.moveTo(-20, H * 0.98 - off);
    g.bezierCurveTo(W * 0.3, H * 0.98 - off, W * 0.34, H * 1.2 - off, W * 0.5, H * 0.98 - off);
    g.bezierCurveTo(W * 0.7, H * 0.7 - off, W * 0.86, H * 1.1 - off, W + 20, H * 0.9 - off);
    g.stroke();
  }
  scene(g, 380, H * 0.45, 300, 158);
  lettering(g, st.name, 1330, H * 0.4, 200, 1120, st.trim, st.accent);
  // Pinstripe scrolls and stars either side of the name.
  g.lineWidth = 5;
  g.strokeStyle = '#fff1c4';
  for (const s of [-1, 1]) {
    for (let k = 0; k < 3; k++) {
      const x = 1330 + s * (120 + k * 150);
      g.beginPath();
      g.moveTo(x, H * 0.72);
      g.bezierCurveTo(x + s * 60, H * 0.6, x + s * 120, H * 0.86, x + s * 130, H * 0.71);
      g.arc(x + s * 116, H * 0.71, 14, s > 0 ? 0 : Math.PI, s > 0 ? Math.PI : 0, s > 0);
      g.stroke();
    }
  }
  for (const [x, y, r] of [[60, 60, 34], [1980, 64, 34], [732, 70, 26], [730, 270, 18], [1330, 300, 22]] as const) star(g, x, y, r, '#ffe27a');
  // Riveted edge moulding.
  g.strokeStyle = 'rgba(20,16,12,.75)';
  g.lineWidth = 12;
  g.strokeRect(6, 6, W - 12, H - 12);
  g.strokeStyle = '#d9dee2';
  g.lineWidth = 6;
  g.strokeRect(9, 9, W - 18, H - 18);
  for (let x = 24; x < W; x += 50) for (const y of [9, H - 9]) { g.fillStyle = '#8b9196'; g.beginPath(); g.arc(x, y, 4, 0, 7); g.fill(); }
  // Road film and scuffs, thickest at the sill.
  const dirt = g.createLinearGradient(0, H * 0.45, 0, H);
  dirt.addColorStop(0, 'rgba(70,56,42,0)');
  dirt.addColorStop(1, 'rgba(70,56,42,.42)');
  g.fillStyle = dirt;
  g.fillRect(0, 0, W, H);
  let seed = st.name.length * 977 + st.plate.charCodeAt(1);
  const rnd = (): number => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
  for (let i = 0; i < 70; i++) {
    g.strokeStyle = rnd() < 0.5 ? 'rgba(230,226,216,.22)' : 'rgba(50,34,24,.3)';
    g.lineWidth = 1 + rnd() * 2;
    const x = rnd() * W;
    const y = H * (0.3 + rnd() * 0.7);
    g.beginPath();
    g.moveTo(x, y);
    g.lineTo(x + 20 + rnd() * 90, y + (rnd() - 0.5) * 10);
    g.stroke();
  }
}

function liveryAtlas(st: JeepneyStyle): CanvasTexture {
  const c = document.createElement('canvas');
  c.width = ATLAS_W;
  c.height = ATLAS_H;
  const g = c.getContext('2d') as CanvasRenderingContext2D;
  g.fillStyle = st.main;
  g.fillRect(0, 0, ATLAS_W, ATLAS_H);
  const into = (key: keyof typeof ART, draw: (w: number, h: number) => void): void => {
    const [x, y, w, h] = ART[key];
    g.save();
    g.beginPath();
    g.rect(x, y, w, h);
    g.clip();
    g.translate(x, y);
    draw(w, h);
    g.restore();
  };
  const panel = (w: number, h: number, bg: string, border: string): void => {
    g.fillStyle = bg;
    g.fillRect(0, 0, w, h);
    g.strokeStyle = border;
    g.lineWidth = h * 0.06;
    g.strokeRect(h * 0.06, h * 0.06, w - h * 0.12, h * 0.88);
  };
  into('flank', () => flankArt(g, st));
  into('fascia', (w, h) => {
    g.fillStyle = st.trim;
    g.fillRect(0, 0, w, h);
    g.fillStyle = st.accent;
    g.fillRect(0, h - 14, w, 14);
    g.fillRect(0, 0, w, 8);
    lettering(g, st.route, w / 2, h * 0.48, 74, 900, '#fff2b8', '#ffd23a');
    g.fillStyle = new Color(st.trim).getHSL({ h: 0, s: 0, l: 0 }).l > 0.5 ? '#14100c' : '#fff1c4';
    for (const x of [w * 0.14, w * 0.86]) { fitText(g, st.via, 48, 440, 'italic 800'); g.textAlign = 'center'; g.fillText(st.via, x, h * 0.5); }
  });
  into('board', (w, h) => {
    panel(w, h, '#f7d640', '#173a8a');
    g.textAlign = 'center';
    g.textBaseline = 'middle';
    g.fillStyle = '#c01818';
    fitText(g, st.route, 128, w - 80, '900');
    g.fillText(st.route, w / 2, h * 0.41);
    g.fillStyle = '#173a8a';
    fitText(g, st.via, 50, w - 120, '800');
    g.fillText(st.via, w / 2, h * 0.79);
  });
  into('rear', (w, h) => {
    panel(w, h, st.accent, '#fff1c4');
    lettering(g, st.name, w / 2, h * 0.5, 110, w - 90, st.trim, '#ffd23a');
  });
  into('plate', (w, h) => {
    panel(w, h, '#f3efe2', '#1c1c1c');
    g.textAlign = 'center';
    g.textBaseline = 'middle';
    g.fillStyle = '#151515';
    fitText(g, st.plate, 92, w - 50, '800');
    g.fillText(st.plate, w / 2, h * 0.46);
    fitText(g, 'METRO MANILA', 26, w - 80, '700');
    g.fillText('METRO MANILA', w / 2, h * 0.82);
  });
  into('flap', (w, h) => {
    g.fillStyle = '#17181a';
    g.fillRect(0, 0, w, h);
    star(g, w / 2, h * 0.36, 52, '#f2c62f');
    g.textAlign = 'center';
    g.fillStyle = '#f4f0e4';
    fitText(g, 'DRIVE SAFE', 54, w - 40);
    g.fillText('DRIVE SAFE', w / 2, h * 0.82);
  });
  into('bonnet', (w, h) => {
    g.fillStyle = st.main;
    g.fillRect(0, 0, w, h);
    lettering(g, st.name, w / 2, h * 0.5, 84, w - 40, st.trim, st.accent);
  });
  into('blessing', (w, h) => {
    g.fillStyle = '#17213f';
    g.fillRect(0, 0, w, h);
    lettering(g, 'HIGHWAY TO HEAVEN', w / 2, h * 0.52, 78, w - 50, '#ffe27a', '#ff9d2e');
  });
  const t = new CanvasTexture(c);
  t.colorSpace = SRGBColorSpace;
  t.anisotropy = 8;
  return t;
}

const HORSE: P2[] = [
  [0.42, 0], [0.52, 0], [0.47, 0.22], [0.55, 0.4], [0.64, 0.56], [0.78, 0.26], [0.92, 0.46], [0.76, 0.74], [0.55, 0.78], [0.25, 0.78], [0.1, 0.94], [0, 1.16],
  [-0.09, 1.34], [-0.16, 1.24], [-0.28, 1.12], [-0.44, 0.95], [-0.37, 0.86], [-0.2, 0.94], [-0.13, 0.82], [-0.2, 0.64], [-0.42, 0.66], [-0.57, 0.45], [-0.49, 0.41],
  [-0.36, 0.53], [-0.12, 0.44], [0.18, 0.45], [0.33, 0.3], [0.33, 0.12],
];

// -------------------------------------------------------------------- vehicle

/**
 * A long-bodied Manila jeepney in local space: nose towards -Z, driver on the left, passengers in through the back.
 * Everything is merged by material except the lettering mesh and the four breakable flank panels. Buckets tagged
 * "#detail" hold small trim that the district hides at a distance.
 */
export function buildJeepney(ctx: Context, id: number, st: JeepneyStyle, x: number, y: number, z: number, yaw: number): void {
  const { batch: b } = ctx;
  b.setFrame(x, y, z, yaw);
  // Road film: everything low on the vehicle picks up dust.
  b.shade = (_x, py) => 0.72 + 0.28 * Math.min(1, Math.max(0, (py - 0.25) / 0.85));

  const { mat, rbox, rod, pipe, slab, plate, lamp } = vehicleKit(b);

  chassis();
  nose();
  body();
  interior();
  roof();
  trimmings();
  lettersAndPanels();

  // Simple colliders that match the silhouette; the flanks are props of their own.
  ctx.solid(0, 0.62, 0.3, 1.9, 0.34, 5.4);
  ctx.solid(0, 1.12, -2.1, 1.35, 0.8, 1.6);
  ctx.solid(0, 1.12, -1.12, 1.9, 0.86, 0.4);
  for (const s of [-1, 1]) ctx.solid(s * 0.71, 1.12, 1.12, 0.46, 0.66, 3.5);
  ctx.solid(0, 2.45, 0.75, 2.14, 0.16, 4.5);
  b.shade = null;
  b.resetFrame();

  function chassis(): void {
    for (const s of [-1, 1]) {
      rbox('paint#nocast', s * 0.42, 0.52, 0, 0.1, 0.16, 5.7, DARK);
      for (const wz of [-2.05, 2.1]) {
        wheel(s, wz);
        // Leaf spring packs.
        for (let k = 0; k < 4; k++) rbox('steel#detail', s * 0.52, 0.4 - k * 0.018, wz, 0.07, 0.014, 1.1 - k * 0.22, '#5a5d60', 0.004);
      }
      // Rubber flaps behind the rear wheels.
      rbox('rubber', s * 0.8, 0.44, 2.66, 0.44, 0.46, 0.015, '#151515', 0.005);
    }
    for (const wz of [-2.05, 2.1]) rod('paint#nocast', [-0.72, 0.42, wz], [0.72, 0.42, wz], 0.05, DARK, 10);
    b.add('paint#nocast', new SphereGeometry(0.17, 14, 10), DARK, mat(0.05, 0.42, 2.1));
    rod('steel#nocast', [0.05, 0.44, 1.95], [0.05, 0.56, -1.2], 0.035, '#6a6d70');
    for (const cz of [-2.7, -1.2, 0.4, 1.4, 2.75]) rbox('paint#nocast', 0, 0.52, cz, 0.8, 0.1, 0.09, DARK);
    // Fuel tank and exhaust.
    b.add('paint#nocast', new CylinderGeometry(0.17, 0.17, 0.75, 18), '#33383c', mat(-0.68, 0.46, 0.5, LATHE_BACK));
    b.add('steel#nocast', new CylinderGeometry(0.09, 0.09, 0.6, 16), '#8b857c', mat(0.66, 0.42, 0.6, LATHE_BACK));
    pipe('steel#nocast', [[0.4, 0.5, -1.4], [0.6, 0.42, -0.6], [0.66, 0.42, 0.6], [0.62, 0.44, 1.35], [0.5, 0.62, 2.1], [0.6, 0.42, 2.7], [0.62, 0.38, 3.1]], 0.03, '#8b857c', 30);
  }

  function wheel(s: number, wz: number): void {
    const spin = new Euler(0, 0, -s * Math.PI / 2);
    const rear = wz > 0;
    // Tyre section: bead, sidewall bulge, shoulder, tread.
    const half: P2[] = [[0.25, -0.1], [0.3, -0.128], [0.36, -0.132], [0.4, -0.115], [0.418, -0.085]];
    const tyre = [...half, ...[...half].reverse().map(([r, h]) => [r, -h] as P2)].map(([r, h]) => new Vector2(r, h));
    const at = s * 0.8;
    b.add('rubber', new LatheGeometry(tyre, 30), '#1a1a1b', mat(at, 0.42, wz, spin));
    if (rear) b.add('rubber', new LatheGeometry(tyre, 18), '#1a1a1b', mat(s * 0.53, 0.42, wz, spin));
    // Tread blocks in two staggered rows.
    for (let i = 0; i < 30; i++) {
      const a = (i / 30) * Math.PI * 2;
      const row = i % 2 ? 1 : -1;
      b.box('rubber#detail', at + row * 0.045, 0.42 + Math.cos(a) * 0.418, wz + Math.sin(a) * 0.418, 0.075, 0.022, 0.05, '#101011', new Euler(a, 0, 0));
    }
    // Whitewall, dished steel rim, hand holes, lug nuts and hub cap.
    b.add('autoPaint#nocast', new TorusGeometry(0.318, 0.012, 5, 30), '#efeadb', mat(at + s * 0.124, 0.42, wz, new Euler(0, Math.PI / 2, 0), new Vector3(1, 1, 0.8)));
    const rim = [[0.262, 0.13], [0.27, 0.115], [0.25, 0.1], [0.235, 0.05], [0.2, 0.03], [0.14, 0.06], [0.1, 0.075], [0, 0.075]].map(([r, h]) => new Vector2(r, h));
    b.add('chrome#nocast', new LatheGeometry(rim, 28), st.horses === 2 ? st.trim : CHROME, mat(at, 0.42, wz, spin));
    for (let i = 0; i < 8; i++) {
      const a = (i / 8) * Math.PI * 2;
      b.add('rubber#detail', new CylinderGeometry(0.022, 0.022, 0.012, 10), '#0c0c0c', mat(at + s * 0.042, 0.42 + Math.cos(a) * 0.19, wz + Math.sin(a) * 0.19, spin));
      if (i % 2) continue;
      b.add('chrome#detail', new CylinderGeometry(0.013, 0.013, 0.03, 6), CHROME, mat(at + s * 0.082, 0.42 + Math.cos(a) * 0.105, wz + Math.sin(a) * 0.105, spin));
    }
    b.add('chrome#detail', new SphereGeometry(0.075, 16, 8, 0, Math.PI * 2, 0, Math.PI / 2), CHROME, mat(at + s * 0.074, 0.42, wz, spin, new Vector3(1, 0.7, 1)));
  }

  function nose(): void {
    // Tall, narrow bonnet that widens back into the scuttle.
    b.add('autoPaint', loft([
      { z: -2.9, outline: roundRect(1.0, 0.72, 1.44, 0.09, 0.05) },
      { z: -2.3, outline: roundRect(1.1, 0.7, 1.5, 0.09, 0.06) },
      { z: -1.5, outline: roundRect(1.26, 0.68, 1.56, 0.09, 0.05) },
      { z: -1.32, outline: roundRect(1.9, 0.62, 1.57, 0.07, 0.03) },
      { z: -0.94, outline: roundRect(1.92, 0.62, 1.57, 0.05, 0.01) },
    ], 0.7), st.main);
    pipe('chrome#detail', [[0, 1.5, -2.92], [0, 1.57, -2.3], [0, 1.62, -1.5]], 0.014, CHROME, 10);
    for (const s of [-1, 1]) {
      // Side louvres, bonnet latches.
      for (let k = 0; k < 8; k++) rbox('paint#detail', s * (0.535 + k * 0.0095), 1.14, -2.55 + k * 0.1, 0.02, 0.26, 0.04, DARK, 0.008, new Euler(0, s * 0.45, 0));
      rbox('chrome#detail', s * 0.56, 1.36, -2.0, 0.03, 0.11, 0.035, CHROME, 0.01);
    }

    // Grille: chrome surround, dark core, fine vertical bars.
    const shell = roundedPath(new Shape(), -0.54, 0.7, 0.54, 1.52, 0.12);
    shell.holes.push(roundedPath(new Path(), -0.44, 0.78, 0.44, 1.42, 0.07));
    plate('chrome#nocast', shell, -2.93, 0.09, CHROME, 0.02);
    rbox('paint#nocast', 0, 1.1, -2.9, 0.92, 0.68, 0.03, '#0c0d0e', 0.01);
    for (let i = 0; i < 17; i++) rod('chrome#detail', [-0.4 + i * 0.05, 0.78, -2.945], [-0.4 + i * 0.05, 1.42, -2.945], 0.0095, CHROME, 6);
    for (const gy of [0.95, 1.25]) rbox('chrome#detail', 0, gy, -2.955, 0.88, 0.022, 0.02, CHROME, 0.006);
    // Badge.
    b.add('chrome#detail', new TorusGeometry(0.085, 0.014, 8, 24), CHROME, mat(0, 1.1, -2.975));
    const badge = new Shape();
    for (let i = 0; i < 10; i++) {
      const a = (i / 10) * Math.PI * 2 + Math.PI / 2;
      const r = i % 2 ? 0.032 : 0.076;
      if (i) badge.lineTo(Math.cos(a) * r, 1.1 + Math.sin(a) * r);
      else badge.moveTo(Math.cos(a) * r, 1.1 + Math.sin(a) * r);
    }
    badge.closePath();
    plate('autoPaint#nocast', badge, -2.975, 0.02, st.trim, 0.003);

    // Bumper, over-riders and bull bar.
    b.add('chrome#nocast', loft([
      { z: -3.16, outline: roundRect(1.98, 0.46, 0.66, 0.05) },
      { z: -3.06, outline: roundRect(2.04, 0.44, 0.68, 0.05) },
    ]), CHROME);
    for (const s of [-1, 1]) {
      rbox('paint#nocast', s * 0.42, 0.55, -2.98, 0.08, 0.1, 0.24, DARK);
      pipe('chrome#nocast', [[s * 0.36, 0.62, -3.12], [s * 0.36, 0.9, -3.12], [s * 0.3, 0.98, -3.1], [0, 0.99, -3.1]], 0.022, CHROME, 14);
      lamp(s * 0.62, 0.8, -3.1, 0.075, '#ffb43a');
      rod('chrome#detail', [s * 0.62, 0.66, -3.1], [s * 0.62, 0.74, -3.08], 0.012, CHROME, 6);
      // Headlamps in pods on the fenders, sidelights above.
      b.add('chrome#nocast', new SphereGeometry(0.155, 20, 14), CHROME, mat(s * 0.72, 1.16, -2.66, undefined, new Vector3(1, 1, 1.35)));
      lamp(s * 0.72, 1.16, -2.83, 0.125, '#8f8772');
      // Fluted lens over a hot filament reflector.
      b.add('glow#nocast', new SphereGeometry(0.062, 16, 6, 0, Math.PI * 2, 0, Math.PI / 2), '#fff4d4', mat(s * 0.72, 1.16, -2.852, LATHE_FWD, new Vector3(1, 0.34, 1)));
      for (let k = -3; k <= 3; k++) {
        const hh = Math.sqrt(0.118 ** 2 - (k * 0.032) ** 2);
        const bow = -2.832 - 0.04 * Math.sqrt(1 - ((k * 0.032) / 0.125) ** 2);
        pipe('glow#detail', [[s * 0.72 + k * 0.032, 1.16 - hh, -2.834], [s * 0.72 + k * 0.032, 1.16, bow], [s * 0.72 + k * 0.032, 1.16 + hh, -2.834]], 0.0022, '#cfc6ac', 8);
      }
      rod('chrome#detail', [s * 0.72, 0.98, -2.6], [s * 0.72, 1.06, -2.62], 0.03, CHROME);
      lamp(s * 0.72, 1.38, -2.68, 0.04, '#ffa02c');
      rod('chrome#detail', [s * 0.72, 1.28, -2.64], [s * 0.72, 1.36, -2.66], 0.01, CHROME, 6);
      fender(s);
    }
    // Chrome horses, the badge of a jeepney with a proud owner.
    const horse = new Shape(HORSE.map(([u, v]) => new Vector2(u, v)));
    const slots = st.horses === 1 ? [0] : st.horses === 2 ? [-0.3, 0.3] : [-0.34, 0, 0.34];
    for (const hx of slots) {
      const g = new ExtrudeGeometry(horse, { depth: 0.1, bevelEnabled: true, bevelSize: 0.022, bevelThickness: 0.045, bevelSegments: 2, curveSegments: 1 });
      const scale = hx === 0 ? 0.33 : 0.28;
      const m = new Matrix4().makeBasis(new Vector3(0, 0, scale), new Vector3(0, scale, 0), new Vector3(-scale, 0, 0)).setPosition(hx + 0.05 * scale, 1.555, -2.4);
      b.add('chrome#nocast', toCreasedNormals(g, 0.9), CHROME, m);
      rbox('chrome#detail', hx, 1.545, -2.33, 0.1, 0.03, 0.34, CHROME, 0.01);
    }
    // Trumpet horns along the bonnet edge.
    for (const s of [-1, 1]) {
      const bell = [[0.012, 0], [0.013, 0.2], [0.02, 0.27], [0.045, 0.34], [0.055, 0.35]].map(([r, h]) => new Vector2(r, h));
      b.add('chrome#detail', new LatheGeometry(bell, 14), CHROME, mat(s * 0.46, 1.6, -1.62, LATHE_FWD));
    }
  }

  function fender(s: number): void {
    const cz = -2.05;
    const cy = 0.42;
    const crown: Vector2[] = [];
    for (let i = 0; i <= 14; i++) {
      const a = Math.PI * 1.03 - (i / 14) * Math.PI * 0.8;
      crown.push(new Vector2(cz + Math.cos(a) * 0.6, cy + Math.sin(a) * 0.6));
    }
    // Sweep off the arch and down into the running board.
    const last = crown[crown.length - 1] as Vector2;
    for (let i = 1; i <= 8; i++) {
      const t = i / 8;
      const e = 1 - (1 - t) ** 2;
      crown.push(new Vector2(last.x + (-1.0 - last.x) * t, last.y + (0.56 - last.y) * e));
    }
    const inner = crown.map((p, i) => {
      const q0 = crown[Math.max(0, i - 1)] as Vector2;
      const q1 = crown[Math.min(crown.length - 1, i + 1)] as Vector2;
      const t = new Vector2().subVectors(q1, q0).normalize();
      return new Vector2(p.x + t.y * 0.045, p.y - t.x * 0.045);
    });
    slab('autoPaint', new Shape([...crown, ...inner.reverse()]), s * 0.79, 0.46, st.main, 0.012);
    pipe('chrome#detail', crown.filter((_, i) => i % 2 === 0).map((p) => [s * 1.022, p.y - 0.012, p.x] as P3), 0.012, CHROME, 32);
    // Inner wheel arch.
    const well = new Shape(crown.map((p) => p.clone()));
    slab('paint#detail', well, s * 0.575, 0.02, DARK, 0);
  }

  function body(): void {
    const Z0 = -0.95;
    const Z1 = 2.94;
    for (const s of [-1, 1]) {
      // Stainless skirt with a cut-out over the rear wheel.
      const skirt = new Shape();
      skirt.moveTo(Z0, 0.5);
      skirt.lineTo(1.56, 0.5);
      skirt.absarc(2.1, 0.42, 0.55, Math.PI - 0.146, 0.146, true);
      skirt.lineTo(Z1, 0.5);
      skirt.lineTo(Z1, 0.8);
      skirt.lineTo(Z0, 0.8);
      skirt.closePath();
      slab('chrome#nocast', skirt, s * 0.955, 0.03, CHROME, 0.004);
      // Pressed ribs on the skirt.
      for (const ry of [0.58, 0.66, 0.74]) rod('chrome#detail', [s * 0.972, ry, Z0 + 0.03], [s * 0.972, ry, ry < 0.7 ? 1.48 : 1.52], 0.009, CHROME, 6);
      // Running board: tread plate with a bright edge.
      rbox('steel#nocast', s * 0.96, 0.5, 0.28, 0.3, 0.035, 2.5, '#aab0b4', 0.008);
      for (let k = 0; k < 24; k++) b.box('chrome#detail', s * 0.98, 0.521, -0.88 + k * 0.1, 0.2, 0.008, 0.018, CHROME);
      rod('chrome#detail', [s * 1.11, 0.5, -0.97], [s * 1.11, 0.5, 1.53], 0.018, CHROME);

      // Studs left standing when the flank panels are shot away.
      for (const pz of [Z0 + 0.03, 0.1, FLANK.z, 1.95, Z1 - 0.03]) rbox('steel#nocast', s * 0.94, 1.18, pz, 0.04, 0.8, 0.05, '#7d8286', 0.006);
      // Window band: four openings with rounded corners.
      const band = roundedPath(new Shape(), Z0, 1.57, Z1, 2.36, 0.03);
      const pitch = (Z1 - Z0 - 0.08) / 4;
      for (let k = 0; k < 4; k++) band.holes.push(roundedPath(new Path(), Z0 + 0.08 + k * pitch, 1.65, Z0 + k * pitch + pitch, 2.27, 0.1));
      slab('autoPaint', band, s * 0.97, 0.05, st.main);
      for (let k = 0; k < 4; k++) {
        const a = Z0 + 0.08 + k * pitch;
        const e = Z0 + k * pitch + pitch;
        const frame = roundedPath(new Shape(), a - 0.012, 1.638, e + 0.012, 2.282, 0.11);
        frame.holes.push(roundedPath(new Path(), a + 0.006, 1.656, e - 0.006, 2.264, 0.094));
        slab('chrome#detail', frame, s * 0.999, 0.014, CHROME, 0.003);
        // Rolled rain curtain with its straps, and a safety rail.
        b.add('cloth#nocast', new CylinderGeometry(0.036, 0.036, e - a - 0.06, 10), '#c9c3ae', mat(s * 0.93, 2.25, (a + e) / 2, LATHE_BACK));
        for (const t of [0.2, 0.8]) b.add('cloth#detail', new CylinderGeometry(0.039, 0.039, 0.025, 10), '#5d2020', mat(s * 0.93, 2.25, a + (e - a) * t, LATHE_BACK));
        rod('chrome#detail', [s * 0.965, 1.76, a], [s * 0.965, 1.76, e], 0.011, CHROME, 6);
      }
      rod('chrome#nocast', [s * 1.0, 1.595, Z0], [s * 1.0, 1.595, Z1], 0.02, CHROME);

      // Windscreen pillar and quarter light ahead of the first opening.
      rbox('autoPaint', s * 0.945, 1.95, -1.13, 0.05, 0.78, 0.06, st.main, 0.012, new Euler(0.1, 0, 0));
    }

    // Split windscreen in a body-colour frame.
    const screen = roundedPath(new Shape(), -0.95, 1.55, 0.95, 2.37, 0.04);
    screen.holes.push(roundedPath(new Path(), -0.89, 1.63, -0.025, 2.29, 0.06), roundedPath(new Path(), 0.025, 1.63, 0.89, 2.29, 0.06));
    plate('autoPaint', screen, -1.17, 0.045, st.main, 0.008, 0.1, 1.96);
    for (const s of [-1, 1]) {
      rbox('glass#nocast', s * 0.457, 1.96, -1.17, 0.88, 0.68, 0.008, '#dfeef0', 0.003, new Euler(0.1, 0, 0));
      rod('rubber#detail', [s * 0.2, 1.62, -1.235], [s * 0.55, 1.86, -1.212], 0.007, '#101010', 6);
      rod('rubber#detail', [s * 0.36, 1.98, -1.198], [s * 0.72, 1.76, -1.222], 0.009, '#101010', 6);
    }

    // Tail: open doorway between two glazed quarters.
    const tail = roundedPath(new Shape(), -0.97, 0.78, 0.97, 2.37, 0.04);
    tail.holes.push(
      roundedPath(new Path(), -0.4, 0.8, 0.4, 2.26, 0.1),
      roundedPath(new Path(), -0.88, 1.65, -0.5, 2.25, 0.08),
      roundedPath(new Path(), 0.5, 1.65, 0.88, 2.25, 0.08),
    );
    plate('autoPaint', tail, 2.95, 0.05, st.main);
    for (const s of [-1, 1]) {
      pipe('chrome#detail', [[s * 0.44, 1.0, 2.99], [s * 0.44, 1.03, 3.05], [s * 0.44, 1.9, 3.05], [s * 0.44, 1.93, 2.99]], 0.016, CHROME, 14);
      lamp(s * 0.8, 1.06, 2.99, 0.06, '#ff2a18', true);
      lamp(s * 0.8, 1.24, 2.99, 0.05, '#ff9a24', true);
      lamp(s * 0.64, 1.06, 2.99, 0.04, '#e8e4da', true, false);
      rbox('glow#nocast', s * 0.9, 0.62, 3.13, 0.1, 0.05, 0.01, '#c81f12', 0.003);
    }
    // Rear step bumper.
    rbox('chrome#nocast', 0, 0.56, 3.08, 1.98, 0.14, 0.09, CHROME, 0.03);
    rbox('steel#nocast', 0, 0.62, 3.0, 0.9, 0.03, 0.3, '#aab0b4', 0.008);
    for (let k = 0; k < 3; k++) b.box('chrome#detail', 0, 0.638, 2.9 + k * 0.09, 0.82, 0.008, 0.02, CHROME);
    // Ladder up to the roof rack.
    for (const lx of [-0.86, -0.56]) pipe('chrome#nocast', [[lx, 0.72, 3.07], [lx, 1.6, 3.08], [lx, 2.42, 3.1], [lx, 2.68, 3.02], [lx, 2.7, 2.85]], 0.015, CHROME, 16);
    for (let k = 0; k < 7; k++) rod('chrome#detail', [-0.86, 0.9 + k * 0.25, 3.08], [-0.56, 0.9 + k * 0.25, 3.08], 0.012, CHROME, 6);
  }

  function interior(): void {
    rbox('steel#nocast', 0, 0.78, 1.0, 1.88, 0.04, 3.9, '#8c9296', 0.006);
    for (let k = 0; k < 9; k++) b.box('steel#detail', -0.36 + k * 0.09, 0.803, 1.0, 0.03, 0.008, 3.8, '#c5cacd');
    for (const s of [-1, 1]) {
      // Lengthways benches: boxed base, buttoned cushions and padded backs.
      rbox('paint#nocast', s * 0.72, 0.98, 1.16, 0.38, 0.38, 3.46, st.trim, 0.01);
      for (let k = 0; k < 6; k++) {
        const pz = -0.28 + k * 0.576;
        rbox('vinyl#nocast', s * 0.7, 1.23, pz, 0.45, 0.13, 0.565, st.seat, 0.045);
        rbox('vinyl#nocast', s * 0.885, 1.47, pz, 0.08, 0.32, 0.565, st.seat, 0.035);
      }
      rod('chrome#detail', [s * 0.478, 1.17, -0.56], [s * 0.478, 1.17, 2.88], 0.012, CHROME, 6);
      // Overhead grab rails.
      rod('chrome#detail', [s * 0.3, 2.2, -0.5], [s * 0.3, 2.2, 2.8], 0.016, CHROME);
      for (const pz of [-0.4, 0.7, 1.7, 2.7]) rod('chrome#detail', [s * 0.3, 2.2, pz], [s * 0.3, 2.36, pz], 0.01, CHROME, 6);
      rbox('glow#nocast', s * 0.62, 2.35, 1.1, 0.035, 0.02, 2.6, s > 0 ? '#4fd0ff' : '#ff5fa8', 0.006);
      // Front seats.
      rbox('vinyl#nocast', s * 0.42, 1.2, -0.62, 0.5, 0.13, 0.42, st.seat, 0.045);
      rbox('vinyl#nocast', s * 0.42, 1.5, -0.42, 0.5, 0.5, 0.09, st.seat, 0.04, new Euler(0.14, 0, 0));
      rbox('paint#nocast', s * 0.42, 0.96, -0.62, 0.44, 0.34, 0.36, DARK, 0.02);
    }
    // Dashboard, instruments, wheel and gear lever.
    rbox('vinyl#nocast', 0, 1.56, -1.0, 1.78, 0.12, 0.2, '#2a1d17', 0.04);
    for (const gx of [-0.52, -0.4, -0.28]) {
      b.add('chrome#detail', new CylinderGeometry(0.045, 0.045, 0.02, 16), CHROME, mat(gx, 1.56, -0.895, LATHE_BACK));
      b.add('glow#nocast', new CylinderGeometry(0.036, 0.036, 0.022, 16), '#d8c48a', mat(gx, 1.56, -0.893, LATHE_BACK));
    }
    const tilt = new Euler(-0.95, 0, 0);
    b.add('vinyl#nocast', new TorusGeometry(0.19, 0.014, 8, 28), '#efe6cf', mat(-0.42, 1.68, -0.78, tilt));
    for (let k = 0; k < 3; k++) b.box('chrome#detail', -0.42, 1.68, -0.78, 0.37, 0.016, 0.01, CHROME, new Euler(-0.95, 0, (k / 3) * Math.PI, 'XYZ'));
    rod('paint#nocast', [-0.42, 1.68, -0.78], [-0.42, 1.44, -0.98], 0.02, DARK);
    rod('chrome#detail', [0, 0.8, -0.72], [0.03, 1.28, -0.66], 0.01, CHROME, 6);
    b.add('autoPaint#nocast', new SphereGeometry(0.032, 12, 8), st.accent, mat(0.03, 1.3, -0.66));
    // Tasselled pelmet over the windscreen and a garland on the mirror.
    for (let k = 0; k < 19; k++) b.add('cloth#detail', new CylinderGeometry(0.03, 0.004, 0.09, 6), k % 2 ? st.trim : st.accent, mat(-0.81 + k * 0.09, 2.27, -1.02));
    rbox('chrome#detail', 0, 2.2, -1.02, 0.3, 0.08, 0.02, CHROME, 0.02);
    b.add('cloth#detail', new TorusGeometry(0.05, 0.011, 6, 16), '#fffbee', mat(0, 2.1, -1.0, undefined, new Vector3(0.7, 1.3, 1)));
  }

  function roof(): void {
    const crown = 0.09;
    b.add('autoPaint', loft([
      { z: -1.72, outline: roundRect(1.86, 2.36, 2.42, 0.025, 0.05) },
      { z: -1.5, outline: roundRect(2.02, 2.37, 2.46, 0.035, 0.08) },
      { z: -1.1, outline: roundRect(2.1, 2.37, 2.49, 0.045, crown) },
      { z: 2.9, outline: roundRect(2.1, 2.37, 2.49, 0.045, crown) },
      { z: 3.08, outline: roundRect(2.04, 2.37, 2.45, 0.035, 0.07) },
    ], 0.7), st.trim);
    // Drip rail right around the edge.
    pipe('chrome#detail', [[-1.055, 2.37, -1.1], [-1.055, 2.37, 1], [-1.055, 2.37, 2.9], [-1.0, 2.37, 3.08], [0, 2.37, 3.1], [1.0, 2.37, 3.08], [1.055, 2.37, 2.9], [1.055, 2.37, 1], [1.055, 2.37, -1.1], [1.01, 2.37, -1.5], [0.92, 2.36, -1.73], [0, 2.36, -1.75], [-0.92, 2.36, -1.73], [-1.01, 2.37, -1.5]], 0.014, CHROME, 70, true);
    // Rack: two rails on posts, with slats.
    for (const s of [-1, 1]) {
      for (const [ry, r] of [[2.68, 0.014], [2.8, 0.019]] as const) rod('chrome#nocast', [s * 0.92, ry, -0.95], [s * 0.92, ry, 2.8], r, CHROME);
      for (let k = 0; k < 7; k++) rod('chrome#detail', [s * 0.92, 2.5, -0.95 + k * 0.625], [s * 0.92, 2.8, -0.95 + k * 0.625], 0.013, CHROME, 6);
    }
    for (const [ry, r] of [[2.68, 0.014], [2.8, 0.019]] as const) for (const rz of [-0.95, 2.8]) rod('chrome#nocast', [-0.92, ry, rz], [0.92, ry, rz], r, CHROME);
    for (let k = 0; k < 9; k++) rbox('steel#detail', 0, 2.605, -0.7 + k * 0.42, 1.8, 0.018, 0.06, '#a9afb3', 0.006);
    // Marker lamps on the brow.
    for (let k = 0; k < 5; k++) lamp(-0.72 + k * 0.36, 2.44, -1.72, 0.028, ['#ff9a24', '#46d06a', '#ff9a24', '#46d06a', '#ff9a24'][k] as string);
    for (const s of [-1, 1]) for (let k = 0; k < 4; k++) rbox('glow#nocast', s * 1.062, 2.43, -0.7 + k * 1.15, 0.02, 0.04, 0.09, ['#ff9a24', '#38d0ff', '#ff5fa8', '#ff9a24'][k] as string, 0.008);
  }

  function trimmings(): void {
    for (const s of [-1, 1]) {
      // Stalk mirrors: one big rectangular, one round.
      pipe('chrome#detail', [[s * 0.95, 1.55, -1.25], [s * 1.12, 1.72, -1.34], [s * 1.16, 2.02, -1.34], [s * 0.97, 2.22, -1.2]], 0.012, CHROME, 16);
      rbox('chrome#nocast', s * 1.17, 1.88, -1.36, 0.17, 0.27, 0.035, CHROME, 0.015);
      rbox('darkGlass#nocast', s * 1.17, 1.88, -1.34, 0.145, 0.24, 0.01, '#ffffff', 0.004);
      rod('chrome#detail', [s * 0.86, 0.98, -2.2], [s * 0.94, 1.42, -2.16], 0.009, CHROME, 6);
      b.add('chrome#detail', new SphereGeometry(0.075, 14, 8, 0, Math.PI * 2, 0, Math.PI / 2), CHROME, mat(s * 0.94, 1.47, -2.16, LATHE_FWD, new Vector3(1, 0.5, 1)));
      // Whip aerials with pennants.
      pipe('chrome#detail', [[s * 0.9, 0.9, -2.45], [s * 0.93, 1.7, -2.43], [s * 0.97, 2.45, -2.3]], 0.005, CHROME, 12);
      const flag = new BufferGeometry();
      flag.setAttribute('position', new Float32BufferAttribute([0, 0, 0, 0, -0.13, 0, 0.02, -0.075, 0.26], 3));
      flag.computeVertexNormals();
      b.add('cloth#detail', flag, s > 0 ? st.accent : st.trim, mat(s * 0.965, 2.42, -2.31));
    }
  }

  function lettersAndPanels(): void {
    const atlas = liveryAtlas(st);
    const paint = (map: CanvasTexture): MeshPhysicalMaterial => new MeshPhysicalMaterial({
      map, roughness: 0.42, metalness: 0.05, clearcoat: 0.8, clearcoatRoughness: 0.14, emissive: '#ffffff', emissiveMap: map, emissiveIntensity: 0.07,
    });

    // Flank art, cut into two breakable panels a side. Each half keeps its share of the picture, broken or whole.
    const halves = ['a', 'b'].map((h, i) => {
      const map = atlas.clone();
      map.repeat.set(0.5, ART.flank[3] / ATLAS_H);
      map.offset.set(i * 0.5, 1 - ART.flank[3] / ATLAS_H);
      const arch = `jeepney-${id}${h}`;
      ctx.destruction.define({
        id: arch, hp: 40, density: 45, surface: 'metal', exterior: paint(map), interior: ctx.mats.steel,
        uv: { mode: 'sign', width: FLANK.width / 2, height: FLANK.height },
        parts: [{ poly: boxPoly(FLANK.width / 2, FLANK.height, 0.05), pieces: 5 }],
      });
      return arch;
    });
    for (const s of [-1, 1]) {
      halves.forEach((arch, i) => {
        const p = new Vector3(s * 0.985, FLANK.y, FLANK.z + (i === 0 ? s : -s) * FLANK.width / 4).applyMatrix4(b.frame);
        ctx.destruction.place(arch, p, yaw + (s * Math.PI) / 2);
      });
    }

    const decals: BufferGeometry[] = [];
    const decal = (key: keyof typeof ART, px: number, py: number, pz: number, w: number, h: number, rot: Euler): void => {
      const [ax, ay, aw, ah] = ART[key];
      const g = new PlaneGeometry(w, h);
      const uv = g.getAttribute('uv');
      for (let i = 0; i < uv.count; i++) uv.setXY(i, (ax + 2 + uv.getX(i) * (aw - 4)) / ATLAS_W, 1 - (ay + 2 + (1 - uv.getY(i)) * (ah - 4)) / ATLAS_H);
      decals.push(g.applyMatrix4(mat(px, py, pz, rot)));
    };
    const FRONT = new Euler(0, Math.PI, 0);
    const BACK = new Euler(0, 0, 0);
    for (const s of [-1, 1]) {
      const side = new Euler(0, (s * Math.PI) / 2, 0);
      decal('fascia', s * 1.0, 2.318, FLANK.z, 3.84, 0.075, side);
      decal('flap', s * 0.8, 0.42, 2.671, 0.36, 0.36, BACK);
    }
    // Route board in a steel tray on the brow.
    rbox('steel#nocast', 0, 2.68, -1.42, 1.74, 0.36, 0.05, '#4a4e52', 0.012, new Euler(0.08, 0, 0));
    for (const s of [-1, 1]) rod('chrome#detail', [s * 0.7, 2.7, -1.4], [s * 0.7, 2.54, -1.12], 0.012, CHROME, 6);
    decal('board', 0, 2.68, -1.449, 1.68, 0.316, new Euler(-0.08, Math.PI, 0, 'YXZ'));
    decal('blessing', 0, 2.335, -1.215, 1.05, 0.075, new Euler(-0.1, Math.PI, 0, 'YXZ'));
    decal('plate', 0, 0.56, -3.168, 0.34, 0.17, FRONT);
    decal('plate', 0.64, 0.92, 2.982, 0.3, 0.13, BACK);
    decal('rear', 0.69, 1.46, 2.982, 0.5, 0.2, BACK);
    const mesh = new Mesh(mergeGeometries(decals, false), paint(atlas));
    mesh.applyMatrix4(b.frame);
    mesh.receiveShadow = true;
    ctx.group.add(mesh);
  }
}
