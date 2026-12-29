import {
  type BufferGeometry, CanvasTexture, Color, CylinderGeometry, Euler, LatheGeometry, Mesh, MeshPhysicalMaterial, Path, PlaneGeometry, Shape, SphereGeometry,
  SRGBColorSpace, TorusGeometry, Vector2, Vector3,
} from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import type { Batcher } from './Batcher';
import { CHROME, DARK, LATHE_BACK, LATHE_FWD, type P2, type P3, fitText, lettering, loft, roundRect, roundedPath, star, vehicleKit } from './VehicleKit';

export interface TricycleStyle {
  main: string;
  trim: string;
  accent: string;
  seat: string;
  /** Operators' association and the unit number painted on every panel. */
  toda: string;
  number: string;
  name: string;
}

const ATLAS_W = 1024;
const ATLAS_H = 768;
/** Pixel rectangles in the livery atlas: x, y, width, height. */
const ART = {
  back: [0, 0, 640, 330],
  nose: [650, 0, 374, 200],
  number: [650, 210, 180, 180],
  plate: [840, 210, 184, 92],
  fare: [840, 310, 184, 230],
  side: [0, 400, 640, 180],
  board: [0, 590, 1024, 170],
} as const satisfies Record<string, readonly [number, number, number, number]>;

function livery(st: TricycleStyle): CanvasTexture {
  const c = document.createElement('canvas');
  c.width = ATLAS_W;
  c.height = ATLAS_H;
  const g = c.getContext('2d') as CanvasRenderingContext2D;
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
  const ground = (w: number, h: number): void => {
    const base = new Color(st.main);
    const grad = g.createLinearGradient(0, 0, 0, h);
    grad.addColorStop(0, `#${base.clone().multiplyScalar(1.1).getHexString()}`);
    grad.addColorStop(1, `#${base.clone().multiplyScalar(0.66).getHexString()}`);
    g.fillStyle = grad;
    g.fillRect(0, 0, w, h);
  };
  const swoosh = (w: number, h: number): void => {
    ([[st.trim, 0, 0.13], ['#fff4d6', 0.12, 0.03], [st.accent, 0.18, 0.07]] as const).forEach(([color, off, t]) => {
      g.strokeStyle = color;
      g.lineWidth = h * t;
      g.beginPath();
      g.moveTo(-10, h * (0.98 - off));
      g.bezierCurveTo(w * 0.35, h * (1.08 - off), w * 0.55, h * (0.62 - off), w + 10, h * (0.86 - off));
      g.stroke();
    });
  };
  const moulding = (w: number, h: number): void => {
    g.strokeStyle = 'rgba(20,16,12,.7)';
    g.lineWidth = 14;
    g.strokeRect(5, 5, w - 10, h - 10);
    g.strokeStyle = '#dde2e5';
    g.lineWidth = 6;
    g.strokeRect(7, 7, w - 14, h - 14);
  };
  into('back', (w, h) => {
    ground(w, h);
    // Rays from the lower corner, then stripes, name and unit number.
    g.globalAlpha = 0.22;
    g.fillStyle = st.trim;
    for (let i = 0; i < 12; i += 2) {
      const a = -Math.PI * 0.5 * (i / 12);
      g.beginPath();
      g.moveTo(0, h);
      g.lineTo(Math.cos(a) * 900, h + Math.sin(a) * 900);
      g.lineTo(Math.cos(a - 0.13) * 900, h + Math.sin(a - 0.13) * 900);
      g.fill();
    }
    g.globalAlpha = 1;
    swoosh(w, h);
    lettering(g, st.name, w / 2, h * 0.36, 112, w - 70, st.trim, st.accent);
    star(g, 52, 52, 22, '#ffe27a');
    star(g, w - 52, 52, 22, '#ffe27a');
    moulding(w, h);
  });
  // The nose and number roundel sit straight on the bodywork, so their backgrounds stay clear.
  into('nose', (w, h) => {
    swoosh(w, h);
    lettering(g, st.number, w / 2, h * 0.4, 100, w - 60, '#fff2b8', '#ffd23a');
  });
  into('side', (w, h) => {
    ground(w, h);
    swoosh(w, h);
    lettering(g, st.name, w * 0.5, h * 0.38, 70, w * 0.8, st.trim, st.accent);
    moulding(w, h);
  });
  into('number', (w, h) => {
    g.beginPath();
    g.arc(w / 2, h / 2, w * 0.46, 0, Math.PI * 2);
    g.fillStyle = '#f5f1e4';
    g.fill();
    g.lineWidth = 9;
    g.strokeStyle = '#15181b';
    g.stroke();
    g.fillStyle = '#15181b';
    g.textAlign = 'center';
    g.textBaseline = 'middle';
    fitText(g, st.number, 84, w * 0.74, '900');
    g.fillText(st.number, w / 2, h * 0.53);
  });
  into('plate', (w, h) => {
    g.fillStyle = '#f3efe2';
    g.fillRect(0, 0, w, h);
    g.lineWidth = 6;
    g.strokeStyle = '#1c1c1c';
    g.strokeRect(5, 5, w - 10, h - 10);
    g.fillStyle = '#151515';
    g.textAlign = 'center';
    g.textBaseline = 'middle';
    fitText(g, `MC ${st.number}7`, 44, w - 30, '800');
    g.fillText(`MC ${st.number}7`, w / 2, h * 0.53);
  });
  into('fare', (w, h) => {
    g.fillStyle = '#fbf7ea';
    g.fillRect(0, 0, w, h);
    g.fillStyle = '#c01818';
    g.fillRect(0, 0, w, 48);
    g.fillStyle = '#ffffff';
    g.textAlign = 'center';
    g.textBaseline = 'middle';
    fitText(g, 'PASAHE', 32, w - 30, '900');
    g.fillText('PASAHE', w / 2, 26);
    g.fillStyle = '#23282c';
    ['Regular  16', 'Estudyante  13', 'Senior  13', 'Special  50'].forEach((t, i) => { fitText(g, t, 21, w - 24, '700'); g.fillText(t, w / 2, 78 + i * 38); });
  });
  into('board', (w, h) => {
    g.fillStyle = '#f7d640';
    g.fillRect(0, 0, w, h);
    g.lineWidth = 14;
    g.strokeStyle = '#173a8a';
    g.strokeRect(9, 9, w - 18, h - 18);
    g.fillStyle = '#c01818';
    g.textAlign = 'center';
    g.textBaseline = 'middle';
    const text = `${st.toda}  ${st.number}`;
    fitText(g, text, 108, w - 90, '900');
    g.fillText(text, w / 2, h * 0.54);
  });
  const t = new CanvasTexture(c);
  t.colorSpace = SRGBColorSpace;
  t.anisotropy = 8;
  return t;
}

/** Motorcycle centre line, sidecar centre line and sidecar half width. */
const BX = -0.5;
const SX = 0.62;
const HALF = 0.53;
const WHEEL = 0.3;

/**
 * A Filipino tricycle in local space, nose towards -Z: a small commuter motorcycle on the left with a roofed passenger
 * sidecar on its right. Fills the batch and returns the lettering mesh.
 */
export function buildTricycle(b: Batcher, st: TricycleStyle, x: number, y: number, z: number, yaw: number): Mesh {
  b.setFrame(x, y, z, yaw);
  b.shade = (_x, py) => 0.7 + 0.3 * Math.min(1, Math.max(0, (py - 0.15) / 0.6));
  const { mat, rbox, rod, pipe, slab, plate, lamp } = vehicleKit(b);

  motorcycle();
  sidecar();
  canopy();
  const letters = artwork();
  b.shade = null;
  b.resetFrame();
  return letters;

  function wheel(wx: number, wz: number, r = WHEEL): void {
    const spin = new Euler(0, 0, Math.PI / 2);
    const k = r / 0.3;
    const half: P2[] = [[0.222, -0.03], [0.25, -0.046], [0.28, -0.042], [0.296, -0.024], [0.3, 0]];
    const tyre = [...half, ...half.slice(0, -1).reverse().map(([a, h]) => [a, -h] as P2)].map(([a, h]) => new Vector2(a * k, h));
    b.add('rubber', new LatheGeometry(tyre, 32), '#18181a', mat(wx, r, wz, spin));
    for (let i = 0; i < 34; i++) {
      const a = (i / 34) * Math.PI * 2;
      b.box('rubber#detail', wx + (i % 2 ? 0.017 : -0.017), r + Math.cos(a) * r, wz + Math.sin(a) * r, 0.034, 0.006, 0.03, '#0f0f10', new Euler(a, 0, 0));
    }
    const rim = [[0.205, -0.022], [0.226, -0.03], [0.232, -0.026], [0.216, 0], [0.232, 0.026], [0.226, 0.03], [0.205, 0.022], [0.205, -0.022]];
    b.add('chrome#nocast', new LatheGeometry(rim.map(([a, h]) => new Vector2(a! * k, h!)), 32), CHROME, mat(wx, r, wz, spin));
    b.add('steel#nocast', new CylinderGeometry(0.058, 0.058, 0.085, 18), '#b9bec2', mat(wx, r, wz, spin));
    for (const s of [-1, 1]) b.add('chrome#detail', new CylinderGeometry(0.066, 0.066, 0.008, 18), CHROME, mat(wx + s * 0.036, r, wz, spin));
    rod('chrome#detail', [wx - 0.075, r, wz], [wx + 0.075, r, wz], 0.012, CHROME);
    // Laced spokes, crossing between the two hub flanges.
    for (let i = 0; i < 28; i++) {
      const s = i % 2 ? 1 : -1;
      const a = (i / 28) * Math.PI * 2;
      const c = a + (i % 4 < 2 ? 0.55 : -0.55);
      rod('chrome#detail', [wx + s * 0.034, r + Math.cos(a) * 0.06, wz + Math.sin(a) * 0.06], [wx, r + Math.cos(c) * 0.212 * k, wz + Math.sin(c) * 0.212 * k], 0.0026, CHROME, 3);
    }
    b.add('chrome#detail', new CylinderGeometry(0.006, 0.006, 0.04, 6), '#222', mat(wx, r - 0.19 * k, wz + 0.02));
  }

  /** Mudguard: an arc band round a wheel from angle a0 to a1, measured from straight behind, over the top. */
  function guard(wx: number, wz: number, r: number, width: number, a0: number, a1: number, color: string, m = 'autoPaint'): void {
    const outer: Vector2[] = [];
    const inner: Vector2[] = [];
    for (let i = 0; i <= 14; i++) {
      const a = a0 + (i / 14) * (a1 - a0);
      outer.push(new Vector2(wz + Math.cos(a) * r, WHEEL + Math.sin(a) * r));
      inner.push(new Vector2(wz + Math.cos(a) * (r - 0.02), WHEEL + Math.sin(a) * (r - 0.02)));
    }
    slab(m, new Shape([...outer, ...inner.reverse()]), wx, width, color, 0.005);
  }

  function motorcycle(): void {
    const FZ = -0.7;
    const RZ = 0.58;
    wheel(BX, FZ);
    wheel(BX, RZ);
    guard(BX, FZ, 0.345, 0.12, 0.25, 2.75, st.main);
    guard(BX, RZ, 0.35, 0.15, -0.15, 2.3, st.main);
    rbox('rubber#nocast', BX, 0.25, RZ + 0.355, 0.13, 0.17, 0.008, '#151515', 0.003);

    // Telescopic fork: chrome stanchions, alloy sliders, rubber gaiters, yokes.
    for (const s of [-1, 1]) {
      const fx = BX + s * 0.078;
      rod('chrome#nocast', [fx, 0.62, -0.575], [fx, 1.0, -0.43], 0.016, CHROME, 10);
      rod('steel#nocast', [fx, 0.29, -0.7], [fx, 0.62, -0.575], 0.024, '#c4c8cb', 10);
      for (let k = 0; k < 6; k++) b.add('rubber#detail', new TorusGeometry(0.022, 0.008, 5, 12), '#141414', mat(fx, 0.63 + k * 0.02, -0.571 + k * 0.0076, new Euler(Math.PI / 2 - 0.365, 0, 0)));
      // Handlebar half: rise, grip, lever and mirror.
      pipe('chrome#nocast', [[BX, 1.03, -0.42], [BX + s * 0.1, 1.04, -0.42], [BX + s * 0.18, 1.12, -0.39], [BX + s * 0.36, 1.12, -0.3]], 0.0115, CHROME, 16);
      rod('rubber#nocast', [BX + s * 0.255, 1.12, -0.355], [BX + s * 0.37, 1.12, -0.295], 0.018, '#121212', 10);
      pipe('chrome#detail', [[BX + s * 0.22, 1.115, -0.39], [BX + s * 0.27, 1.11, -0.41], [BX + s * 0.36, 1.1, -0.35]], 0.006, CHROME, 8);
      rbox('paint#detail', BX + s * 0.225, 1.12, -0.37, 0.045, 0.045, 0.05, DARK, 0.01);
      rod('chrome#detail', [BX + s * 0.2, 1.13, -0.38], [BX + s * 0.29, 1.32, -0.4], 0.006, CHROME);
      b.add('chrome#nocast', new SphereGeometry(0.056, 14, 6, 0, Math.PI * 2, 0, Math.PI / 2), CHROME, mat(BX + s * 0.3, 1.36, -0.4, LATHE_FWD, new Vector3(1, 0.5, 1)));
      b.add('darkGlass#detail', new CylinderGeometry(0.05, 0.05, 0.004, 16), '#ffffff', mat(BX + s * 0.3, 1.36, -0.397, LATHE_BACK));
      // Indicators.
      rod('chrome#detail', [BX + s * 0.08, 0.93, -0.5], [BX + s * 0.17, 0.93, -0.52], 0.006, CHROME);
      lamp(BX + s * 0.18, 0.93, -0.53, 0.028, '#ff9a24');
      rod('chrome#detail', [BX + s * 0.05, 0.72, 0.84], [BX + s * 0.15, 0.72, 0.86], 0.006, CHROME);
      lamp(BX + s * 0.16, 0.72, 0.87, 0.026, '#ff9a24', true);
      // Twin rear shocks with coil springs.
      const sx = BX + s * 0.105;
      rod('chrome#nocast', [sx, 0.33, 0.57], [sx, 0.7, 0.46], 0.012, CHROME);
      for (let k = 0; k < 8; k++) b.add('chrome#detail', new TorusGeometry(0.027, 0.0055, 5, 12), k % 2 ? CHROME : st.accent, mat(sx, 0.41 + k * 0.031, 0.546 - k * 0.0092, new Euler(Math.PI / 2 - 0.29, 0, 0)));
      // Swinging arm and pegs.
      rod('paint#nocast', [BX + s * 0.075, 0.36, 0.14], [BX + s * 0.08, 0.3, 0.6], 0.016, DARK);
      rod('rubber#nocast', [BX + s * 0.09, 0.32, 0.02], [BX + s * 0.2, 0.32, 0.02], 0.014, '#141414');
    }
    for (const [yy, zz] of [[0.86, -0.485], [1.0, -0.43]] as const) rbox('paint#nocast', BX, yy, zz, 0.21, 0.028, 0.06, DARK, 0.01, new Euler(-0.36, 0, 0));

    // Cradle frame.
    pipe('paint#nocast', [[BX, 0.96, -0.4], [BX, 0.6, -0.3], [BX, 0.27, -0.17], [BX, 0.24, 0.02], [BX, 0.32, 0.18], [BX, 0.72, 0.24]], 0.017, DARK, 28);
    pipe('paint#nocast', [[BX, 0.92, -0.42], [BX, 0.78, -0.1], [BX, 0.74, 0.3], [BX, 0.74, 0.82]], 0.017, DARK, 20);

    // Single-cylinder engine: finned barrel and head on a split crankcase.
    rbox('steel#nocast', BX, 0.36, -0.0, 0.17, 0.2, 0.34, '#a4a9ad', 0.05);
    for (const s of [-1, 1]) {
      b.add('steel#nocast', new CylinderGeometry(0.085, 0.092, 0.035, 22), '#c0c4c7', mat(BX + s * 0.098, 0.37, 0.05, new Euler(0, 0, s * -Math.PI / 2)));
      b.add('steel#detail', new CylinderGeometry(0.05, 0.055, 0.03, 18), '#c0c4c7', mat(BX + s * 0.098, 0.36, -0.11, new Euler(0, 0, s * -Math.PI / 2)));
      for (let k = 0; k < 5; k++) {
        const a = (k / 5) * Math.PI * 2;
        b.add('chrome#detail', new CylinderGeometry(0.006, 0.006, 0.01, 6), CHROME, mat(BX + s * 0.118, 0.37 + Math.cos(a) * 0.073, 0.05 + Math.sin(a) * 0.073, new Euler(0, 0, Math.PI / 2)));
      }
    }
    rbox('steel#nocast', BX, 0.56, -0.1, 0.085, 0.24, 0.085, '#6d7174', 0.02, new Euler(-0.2, 0, 0));
    for (let k = 0; k < 10; k++) rbox('steel#nocast', BX, 0.465 + k * 0.022, -0.081 - k * 0.0045, k > 6 ? 0.165 : 0.15, 0.007, k > 6 ? 0.165 : 0.15, '#9aa0a4', 0.003, new Euler(-0.2, 0, 0));
    b.add('steel#detail', new CylinderGeometry(0.03, 0.03, 0.08, 12), '#b5babd', mat(BX, 0.6, 0.02, LATHE_BACK));
    rbox('paint#nocast', BX, 0.58, 0.14, 0.12, 0.16, 0.13, DARK, 0.03);
    // Exhaust on the outer side.
    pipe('chrome#nocast', [[BX, 0.6, -0.19], [BX - 0.03, 0.55, -0.29], [BX - 0.1, 0.34, -0.26], [BX - 0.13, 0.25, -0.1], [BX - 0.14, 0.25, 0.25]], 0.017, CHROME, 26);
    const can = [[0.017, 0], [0.036, 0.06], [0.042, 0.12], [0.042, 0.46], [0.034, 0.5], [0.014, 0.505], [0.014, 0.54]].map(([r, h]) => new Vector2(r, h));
    b.add('chrome#nocast', new LatheGeometry(can, 16), CHROME, mat(BX - 0.14, 0.25, 0.25, new Euler(Math.PI / 2 - 0.09, 0, 0)));
    for (let k = 0; k < 5; k++) rbox('rubber#detail', BX - 0.184, 0.262 + k * 0.001, 0.4 + k * 0.045, 0.004, 0.035, 0.018, '#141414', 0.002);
    // Kick-start, gear lever, chain case.
    pipe('chrome#detail', [[BX - 0.12, 0.36, 0.08], [BX - 0.16, 0.42, 0.14], [BX - 0.16, 0.56, 0.18], [BX - 0.22, 0.57, 0.18]], 0.009, CHROME, 12);
    rbox('chrome#nocast', BX + 0.095, 0.37, 0.34, 0.012, 0.07, 0.5, CHROME, 0.005, new Euler(0.13, 0, 0));

    // Teardrop tank with a stripe, cap and knee pads.
    const station = (zz: number, w: number, y0: number, y1: number): { z: number; outline: P2[] } => ({ z: zz, outline: roundRect(w, y0, y1, Math.min(w, y1 - y0) * 0.36, 0.015, BX) });
    b.add('autoPaint', loft([
      station(-0.4, 0.1, 0.86, 0.95), station(-0.36, 0.2, 0.8, 1.0), station(-0.26, 0.255, 0.77, 1.025), station(-0.12, 0.25, 0.77, 1.005), station(0.02, 0.18, 0.78, 0.93), station(0.08, 0.1, 0.79, 0.87),
    ], 1.1), st.main);
    for (const s of [-1, 1]) {
      rbox('autoPaint#nocast', BX + s * 0.126, 0.92, -0.2, 0.012, 0.035, 0.22, st.trim, 0.005);
      rbox('rubber#nocast', BX + s * 0.122, 0.85, -0.08, 0.02, 0.08, 0.13, '#151515', 0.009);
      rbox('autoPaint#nocast', BX + s * 0.085, 0.61, 0.22, 0.03, 0.17, 0.2, st.trim, 0.014);
    }
    b.add('chrome#nocast', new CylinderGeometry(0.036, 0.04, 0.02, 18), CHROME, mat(BX, 1.045, -0.22));

    // Long stitched seat and tail.
    b.add('vinyl', loft([
      station(0.02, 0.17, 0.79, 0.87), station(0.1, 0.23, 0.78, 0.885), station(0.34, 0.25, 0.77, 0.89), station(0.42, 0.25, 0.77, 0.925), station(0.74, 0.23, 0.79, 0.935), station(0.8, 0.17, 0.81, 0.91),
    ], 1), '#1b1b1d');
    for (let k = 0; k < 6; k++) rbox('vinyl#detail', BX, 0.905 + (k > 2 ? 0.044 : 0.0), 0.13 + k * 0.1 + (k > 2 ? 0.05 : 0), 0.19, 0.006, 0.008, st.trim, 0.002);
    pipe('chrome#nocast', [[BX - 0.13, 0.84, 0.5], [BX - 0.14, 0.9, 0.8], [BX, 0.92, 0.92], [BX + 0.14, 0.9, 0.8], [BX + 0.13, 0.84, 0.5]], 0.011, CHROME, 22);
    lamp(BX, 0.73, 0.87, 0.045, '#ff2a18', true);

    // Headlamp, clocks and cables.
    lamp(BX, 0.93, -0.57, 0.088, '#8f8772');
    b.add('chrome#nocast', new SphereGeometry(0.1, 18, 12), CHROME, mat(BX, 0.93, -0.52, undefined, new Vector3(1, 1, 0.95)));
    b.add('glow#nocast', new SphereGeometry(0.044, 14, 5, 0, Math.PI * 2, 0, Math.PI / 2), '#fff4d4', mat(BX, 0.93, -0.586, LATHE_FWD, new Vector3(1, 0.36, 1)));
    for (const s of [-1, 1]) {
      b.add('chrome#nocast', new CylinderGeometry(0.043, 0.038, 0.05, 18), CHROME, mat(BX + s * 0.05, 1.07, -0.47, new Euler(0.6, 0, 0)));
      b.add('glow#detail', new CylinderGeometry(0.035, 0.035, 0.052, 18), '#cfc7a4', mat(BX + s * 0.05, 1.0712, -0.4695, new Euler(0.6, 0, 0)));
      pipe('rubber#detail', [[BX + s * 0.22, 1.12, -0.38], [BX + s * 0.17, 1.17, -0.52], [BX + s * 0.05, 1.0, -0.62], [BX + s * 0.03, 0.8, -0.42]], 0.005, '#111', 18);
    }
  }

  function sidecar(): void {
    const X0 = SX - HALF;
    const X1 = SX + HALF;
    // Tubular chassis bolted to the motorcycle at three points.
    for (const px of [X0 + 0.05, X1 - 0.05]) pipe('paint#nocast', [[px, 0.42, -0.84], [px, 0.33, -0.7], [px, 0.31, 0], [px, 0.31, 0.78]], 0.02, DARK, 16);
    for (const pz of [-0.6, -0.1, 0.3, 0.74]) rod('paint#nocast', [X0, 0.31, pz], [X1, 0.31, pz], 0.017, DARK);
    for (const [y0, pz, y1, qz] of [[0.3, -0.2, 0.31, -0.3], [0.33, 0.16, 0.31, 0.3], [0.72, 0.32, 0.6, 0.45]] as const) {
      rod('paint#nocast', [BX + 0.02, y0, pz], [X0 + 0.03, y1, qz], 0.018, DARK);
      rbox('steel#detail', BX + 0.06, y0, pz, 0.05, 0.05, 0.05, '#8c9195', 0.008);
    }

    // Wheel, mudguard and leaf spring.
    const WX = X1 + 0.1;
    wheel(WX, 0.3);
    guard(WX, 0.3, 0.35, 0.17, 0.05, Math.PI - 0.05, st.trim);
    const lip: P3[] = [];
    for (let i = 0; i <= 10; i++) { const a = 0.05 + (i / 10) * (Math.PI - 0.1); lip.push([WX + 0.085, WHEEL + Math.sin(a) * 0.343, 0.3 + Math.cos(a) * 0.343]); }
    pipe('chrome#detail', lip, 0.008, CHROME, 26);
    for (let k = 0; k < 4; k++) rbox('steel#nocast', X1 + 0.025, 0.27 - k * 0.012, 0.3, 0.035, 0.009, 0.72 - k * 0.15, '#606468', 0.003);

    // Rounded nose, floor, seat box.
    b.add('autoPaint', loft([
      { z: -0.95, outline: roundRect(0.72, 0.46, 0.86, 0.12, 0.02, SX) },
      { z: -0.9, outline: roundRect(0.88, 0.41, 0.95, 0.13, 0.03, SX) },
      { z: -0.78, outline: roundRect(1.02, 0.36, 1.03, 0.11, 0.03, SX) },
      { z: -0.62, outline: roundRect(HALF * 2, 0.34, 1.06, 0.07, 0.02, SX) },
    ], 0.75), st.main);
    rbox('steel#nocast', SX, 0.36, 0.08, HALF * 2 - 0.02, 0.03, 1.42, '#8c9296', 0.006);
    for (let k = 0; k < 9; k++) b.box('chrome#detail', SX, 0.379, -0.52 + k * 0.08, 0.86, 0.006, 0.014, CHROME);
    rbox('paint#nocast', SX, 0.54, 0.5, HALF * 2 - 0.08, 0.34, 0.48, st.trim, 0.01);
    for (const s of [-1, 1]) rbox('vinyl#nocast', SX + s * 0.243, 0.76, 0.46, 0.475, 0.12, 0.52, st.seat, 0.045);
    for (const s of [-1, 1]) rbox('vinyl#nocast', SX + s * 0.243, 1.0, 0.7, 0.475, 0.42, 0.09, st.seat, 0.04, new Euler(0.12, 0, 0));
    // Fold-down jump seat facing the bench.
    rbox('vinyl#nocast', SX, 0.66, -0.5, 0.6, 0.06, 0.2, st.seat, 0.025);
    for (const s of [-1, 1]) rod('chrome#detail', [SX + s * 0.24, 0.63, -0.44], [SX + s * 0.24, 0.38, -0.56], 0.01, CHROME);

    // Flanks: a full panel beside the rider, a swept entry on the kerb side.
    const inner = new Shape();
    inner.moveTo(-0.64, 0.36);
    inner.lineTo(0.8, 0.36);
    inner.lineTo(0.8, 1.12);
    inner.lineTo(-0.5, 1.02);
    inner.lineTo(-0.64, 1.04);
    inner.closePath();
    slab('autoPaint', inner, X0 + 0.01, 0.035, st.main);
    const kerb = new Shape();
    kerb.moveTo(-0.64, 0.36);
    kerb.lineTo(0.8, 0.36);
    kerb.lineTo(0.8, 1.12);
    kerb.lineTo(0.42, 1.04);
    kerb.bezierCurveTo(0.2, 1.0, 0.22, 0.56, 0.02, 0.5);
    kerb.lineTo(-0.34, 0.5);
    kerb.bezierCurveTo(-0.5, 0.54, -0.44, 0.98, -0.64, 1.04);
    kerb.closePath();
    slab('autoPaint', kerb, X1 - 0.01, 0.035, st.main);
    pipe('chrome#nocast', [[X1 + 0.012, 1.13, 0.8], [X1 + 0.012, 1.05, 0.42], [X1 + 0.012, 0.8, 0.18], [X1 + 0.012, 0.51, 0.02], [X1 + 0.012, 0.51, -0.34], [X1 + 0.012, 0.8, -0.47], [X1 + 0.012, 1.05, -0.64]], 0.014, CHROME, 34);
    pipe('chrome#nocast', [[X0 - 0.01, 1.13, 0.8], [X0 - 0.01, 1.03, -0.5], [X0 - 0.01, 1.05, -0.64]], 0.014, CHROME, 14);
    // Step plate.
    rbox('steel#nocast', X1 + 0.07, 0.36, -0.2, 0.16, 0.022, 0.42, '#aab0b4', 0.006);
    for (let k = 0; k < 5; k++) b.box('chrome#detail', X1 + 0.07, 0.374, -0.35 + k * 0.075, 0.12, 0.006, 0.012, CHROME);

    // Windscreen and back wall, both with rounded openings.
    const screen = roundedPath(new Shape(), X0, 1.02, X1, 1.8, 0.05);
    screen.holes.push(roundedPath(new Path(), X0 + 0.055, 1.1, X1 - 0.055, 1.74, 0.09));
    plate('autoPaint', screen, -0.6, 0.04, st.main, 0.008, 0.08, 1.02);
    rbox('glass#nocast', SX, 1.42, -0.568, HALF * 2 - 0.1, 0.65, 0.006, '#dfeef0', 0.002, new Euler(0.08, 0, 0));
    rod('rubber#detail', [SX - 0.1, 1.09, -0.62], [SX + 0.22, 1.42, -0.595], 0.007, '#101010');
    const wall = roundedPath(new Shape(), X0, 0.36, X1, 1.8, 0.05);
    wall.holes.push(roundedPath(new Path(), X0 + 0.14, 1.24, X1 - 0.14, 1.68, 0.09));
    plate('autoPaint', wall, 0.8, 0.035, st.main);
    const ring = roundedPath(new Shape(), X0 + 0.125, 1.225, X1 - 0.125, 1.695, 0.1);
    ring.holes.push(roundedPath(new Path(), X0 + 0.145, 1.245, X1 - 0.145, 1.675, 0.085));
    plate('chrome#detail', ring, 0.822, 0.014, CHROME, 0.003);

    // Nose brightwork: bumper hoop, twin lamps, chrome strip, rear lamps.
    pipe('chrome#nocast', [[SX - 0.44, 0.4, -0.82], [SX - 0.42, 0.42, -1.0], [SX, 0.42, -1.04], [SX + 0.42, 0.42, -1.0], [SX + 0.44, 0.4, -0.82]], 0.018, CHROME, 24);
    pipe('chrome#nocast', [[SX - 0.3, 0.42, -1.02], [SX - 0.28, 0.58, -1.03], [SX + 0.28, 0.58, -1.03], [SX + 0.3, 0.42, -1.02]], 0.013, CHROME, 18);
    pipe('chrome#detail', [[SX, 1.08, -0.64], [SX, 1.045, -0.8], [SX, 0.95, -0.925]], 0.009, CHROME, 10);
    for (const s of [-1, 1]) {
      lamp(SX + s * 0.4, 0.87, -0.9, 0.055, '#ffefc8');
      lamp(SX + s * 0.42, 0.64, -0.935, 0.03, '#ff9a24');
      lamp(SX + s * 0.44, 0.56, 0.83, 0.042, '#ff2a18', true);
      lamp(SX + s * 0.44, 0.68, 0.83, 0.032, '#ff9a24', true);
      rbox('chrome#nocast', SX + s * 0.4, 0.4, 0.86, 0.16, 0.06, 0.05, CHROME, 0.015);
    }
    rbox('rubber#nocast', WX, 0.27, 0.67, 0.17, 0.2, 0.008, '#151515', 0.003);
  }

  function canopy(): void {
    const X0 = SX - HALF;
    const X1 = SX + HALF;
    const CX = 0.2;
    const W = 2.2;
    // Posts: chrome uprights on the sidecar, a bent pair reaching over the rider.
    rod('chrome#nocast', [X1 - 0.02, 0.9, 0.25], [X1 - 0.02, 1.8, 0.25], 0.014, CHROME);
    rod('chrome#nocast', [X0, 1.05, 0.05], [X0, 1.8, 0.05], 0.014, CHROME);
    pipe('chrome#nocast', [[X0, 1.08, -0.62], [BX + 0.3, 1.5, -0.76], [BX - 0.3, 1.72, -0.82], [BX - 0.42, 1.8, -0.8]], 0.013, CHROME, 20);
    pipe('chrome#nocast', [[X0, 1.1, 0.78], [BX + 0.32, 1.4, 0.8], [BX - 0.1, 1.72, 0.8], [BX - 0.4, 1.8, 0.78]], 0.013, CHROME, 20);

    b.add('autoPaint', loft([
      { z: -1.08, outline: roundRect(W - 0.24, 1.79, 1.83, 0.018, 0.03, CX) },
      { z: -0.94, outline: roundRect(W - 0.06, 1.79, 1.85, 0.025, 0.06, CX) },
      { z: -0.7, outline: roundRect(W, 1.79, 1.86, 0.03, 0.08, CX) },
      { z: 0.8, outline: roundRect(W, 1.79, 1.86, 0.03, 0.08, CX) },
      { z: 0.98, outline: roundRect(W - 0.08, 1.79, 1.84, 0.02, 0.05, CX) },
    ], 0.7), st.trim);
    const e = W / 2 + 0.006;
    pipe('chrome#nocast', [[CX - e, 1.795, -0.7], [CX - e, 1.795, 0.8], [CX - e + 0.05, 1.795, 0.98], [CX, 1.795, 0.995], [CX + e - 0.05, 1.795, 0.98], [CX + e, 1.795, 0.8], [CX + e, 1.795, -0.7], [CX + e - 0.04, 1.795, -0.95], [CX + e - 0.13, 1.795, -1.09], [CX, 1.795, -1.1], [CX - e + 0.13, 1.795, -1.09], [CX - e + 0.04, 1.795, -0.95]], 0.011, CHROME, 60, true);
    // Quilted headliner with a cool strip light.
    rbox('vinyl#nocast', SX, 1.775, 0.05, HALF * 2 - 0.04, 0.02, 1.3, '#d9cfb6', 0.008);
    for (let k = 0; k < 5; k++) b.box('vinyl#detail', SX, 1.763, -0.45 + k * 0.25, HALF * 2 - 0.06, 0.005, 0.01, '#9d9278');
    rbox('glow#nocast', SX, 1.757, 0.15, 0.5, 0.015, 0.03, '#5fd6ff', 0.005);

    // Scalloped valance around the front and kerb side.
    const n = 16;
    for (let k = 0; k < n; k++) {
      const px = CX - W / 2 + 0.16 + (k / (n - 1)) * (W - 0.32);
      b.add('cloth#nocast', new CylinderGeometry(0.056, 0.012, 0.075, 7), k % 2 ? st.accent : '#f4ecd6', mat(px, 1.755, -1.03, undefined, new Vector3(1, 1, 0.18)));
    }
    for (let k = 0; k < 13; k++) b.add('cloth#nocast', new CylinderGeometry(0.056, 0.012, 0.075, 7), k % 2 ? st.accent : '#f4ecd6', mat(CX + W / 2 - 0.03, 1.755, -0.62 + k * 0.115, undefined, new Vector3(0.18, 1, 1)));
    // Rolled rain curtain over the entry.
    b.add('cloth#nocast', new CylinderGeometry(0.032, 0.032, 0.72, 10), '#cfd6d2', mat(X1 - 0.03, 1.72, 0.38, LATHE_BACK));
    for (const pz of [0.12, 0.62]) b.add('cloth#detail', new CylinderGeometry(0.035, 0.035, 0.022, 10), st.accent, mat(X1 - 0.03, 1.72, pz, LATHE_BACK));

    // Clear storm shield in front of the rider.
    const shield = roundedPath(new Shape(), BX - 0.33, 1.42, BX + 0.38, 1.78, 0.06);
    shield.holes.push(roundedPath(new Path(), BX - 0.312, 1.438, BX + 0.362, 1.762, 0.05));
    plate('chrome#nocast', shield, -0.84, 0.014, CHROME, 0.003, 0.12, 1.78);
    rbox('glass#nocast', BX + 0.025, 1.6, -0.862, 0.68, 0.33, 0.005, '#dfeef0', 0.002, new Euler(0.12, 0, 0));

    // Low luggage rack with a rope-tied sack, brow lamps, pennant aerials.
    for (const s of [-1, 1]) {
      rod('chrome#nocast', [SX + s * 0.42, 2.0, -0.35], [SX + s * 0.42, 2.0, 0.72], 0.012, CHROME);
      for (const pz of [-0.35, 0.18, 0.72]) rod('chrome#detail', [SX + s * 0.42, 1.87, pz], [SX + s * 0.42, 2.0, pz], 0.01, CHROME);
    }
    for (const pz of [-0.35, 0.18, 0.72]) rod('chrome#nocast', [SX - 0.42, 2.0, pz], [SX + 0.42, 2.0, pz], 0.01, CHROME);
    b.add('cloth', new SphereGeometry(0.24, 16, 10), '#b79b6c', mat(SX + 0.06, 2.04, 0.42, new Euler(0, 0.3, 0), new Vector3(1.25, 0.5, 0.85)));
    pipe('cloth#detail', [[SX + 0.06, 1.95, 0.16], [SX + 0.06, 2.165, 0.42], [SX + 0.06, 1.95, 0.68]], 0.007, '#3e6f3c', 12);
    for (let k = 0; k < 5; k++) lamp(CX - 0.7 + k * 0.35, 1.835, -1.075, 0.02, ['#ff9a24', '#46d06a', '#ff5fa8', '#46d06a', '#ff9a24'][k] as string);
    for (const s of [-1, 1]) pipe('chrome#detail', [[CX + s * 0.8, 1.85, -0.9], [CX + s * 0.82, 2.2, -0.88], [CX + s * 0.86, 2.55, -0.78]], 0.004, CHROME, 10);
  }

  function artwork(): Mesh {
    const map = livery(st);
    const parts: BufferGeometry[] = [];
    const decal = (key: keyof typeof ART, px: number, py: number, pz: number, w: number, h: number, rot: Euler): void => {
      const [ax, ay, aw, ah] = ART[key];
      const g = new PlaneGeometry(w, h);
      const uv = g.getAttribute('uv');
      for (let i = 0; i < uv.count; i++) uv.setXY(i, (ax + 2 + uv.getX(i) * (aw - 4)) / ATLAS_W, 1 - (ay + 2 + (1 - uv.getY(i)) * (ah - 4)) / ATLAS_H);
      parts.push(g.applyMatrix4(mat(px, py, pz, rot)));
    };
    const FRONT = new Euler(0, Math.PI, 0);
    const BACK = new Euler(0, 0, 0);
    decal('back', SX, 0.92, 0.8195, 0.9, 0.46, BACK);
    decal('nose', SX, 0.71, -0.954, 0.5, 0.22, FRONT);
    decal('number', SX + HALF + 0.0095, 0.88, 0.6, 0.24, 0.24, new Euler(0, Math.PI / 2, 0));
    decal('side', SX - HALF - 0.0095, 0.72, 0.1, 0.96, 0.27, new Euler(0, -Math.PI / 2, 0));
    decal('plate', BX, 0.6, 0.945, 0.2, 0.1, new Euler(-0.15, 0, 0));
    rbox('steel#nocast', BX, 0.6, 0.938, 0.21, 0.11, 0.008, '#4a4e52', 0.003, new Euler(-0.15, 0, 0));
    decal('fare', SX + 0.24, 0.86, -0.61, 0.16, 0.2, BACK);
    // Association board standing on the brow.
    rbox('steel#nocast', SX, 1.985, -0.8, 1.06, 0.2, 0.03, '#4a4e52', 0.008, new Euler(0.08, 0, 0));
    decal('board', SX, 1.985, -0.8175, 1.02, 0.168, new Euler(-0.08, Math.PI, 0, 'YXZ'));
    for (const s of [-1, 1]) rod('chrome#detail', [SX + s * 0.42, 1.99, -0.78], [SX + s * 0.42, 1.89, -0.6], 0.008, CHROME);
    const mesh = new Mesh(mergeGeometries(parts, false), new MeshPhysicalMaterial({
      map, roughness: 0.42, metalness: 0.05, clearcoat: 0.8, clearcoatRoughness: 0.14, emissive: '#ffffff', emissiveMap: map, emissiveIntensity: 0.07, alphaTest: 0.5,
    }));
    mesh.applyMatrix4(b.frame);
    mesh.receiveShadow = true;
    return mesh;
  }
}
