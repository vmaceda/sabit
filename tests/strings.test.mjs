import assert from 'node:assert/strict';
import { test } from 'node:test';
import { BufferAttribute, BufferGeometry, Group, Mesh, MeshBasicMaterial, Vector3 } from 'three';
import { createServer } from 'vite';

const vite = await createServer({ server: { middlewareMode: true, hmr: false, ws: false }, appType: 'custom', logLevel: 'error' });
const { Cables, along } = await vite.ssrLoadModule('/src/world/Cables.ts');
test.after(() => vite.close());

const floor = { raycast: () => ({ point: new Vector3(0, 0, 0), distance: 9 }) };
const string = { a: new Vector3(-10, 10, 0), b: new Vector3(10, 10, 0), sag: 1, r: 0.012, dressed: true };

/** Nineteen flags on the string, and one triangle of a shirt far away. */
function scene() {
  const pos = [];
  const uv = [];
  for (let i = 1; i < 20; i++) {
    const p = along(string, i / 20);
    pos.push(p.x - 0.17, p.y, 0, p.x, p.y - 0.42, 0, p.x + 0.17, p.y, 0);
    uv.push(i, 0, i, 0.85, i, 0);
  }
  pos.push(0, 3, 5, 1, 3, 5, 0, 2, 5);
  uv.push(0, 0, 0, 0, 0, 0);
  const g = new BufferGeometry();
  g.setAttribute('position', new BufferAttribute(new Float32Array(pos), 3));
  g.setAttribute('uv', new BufferAttribute(new Float32Array(uv), 2));
  const m = new Mesh(g, new MeshBasicMaterial());
  m.name = 'laundry';
  const map = new Group();
  map.add(m);
  return { map, g };
}
const shown = (g) => { let n = 0; for (let t = 0; t < g.index.count; t += 3) if (g.index.array[t] !== g.index.array[t + 1]) n++; return n; };

test('a string of flags tied to what fell comes down with all its flags, and hangs again in the next round', () => {
  const { map, g } = scene();
  const c = new Cables(floor);
  c.enter([string], new MeshBasicMaterial(), map);
  const before = c.group.children.length;
  assert.equal(c.drop([9, 0, -5], [20, 12, 5]), 1);
  c.fixedUpdate(1 / 60);
  assert.equal(shown(g), 1, 'only the shirt far away is still in the map');
  assert.equal(c.live.length, 0, 'there is no current in a string of flags');
  for (let i = 0; i < 60 * 15; i++) c.fixedUpdate(1 / 60);
  const pieces = c.group.children.slice(before);
  assert.equal(pieces.reduce((s, m) => s + m.geometry.getAttribute('position').count, 0), 19 * 3);
  for (const m of pieces) {
    const p = m.geometry.getAttribute('position');
    let low = Infinity;
    for (let i = 0; i < p.count; i++) {
      assert.ok(Number.isFinite(p.getX(i)) && p.getY(i) >= 0.01);
      assert.ok(p.getX(i) < -2 || p.getY(i) < 1.5, 'nothing is left in the air where the far end was');
      low = Math.min(low, p.getY(i));
    }
    assert.ok(low < 1);
  }
  c.reset();
  assert.equal(shown(g), 20);
  assert.equal(c.group.children.length, before);
});

test('a string that touches nothing of what fell stays up', () => {
  const { map } = scene();
  const c = new Cables(floor);
  c.enter([string], new MeshBasicMaterial(), map);
  assert.equal(c.drop([20, 0, -5], [30, 12, 5]), 0);
});
