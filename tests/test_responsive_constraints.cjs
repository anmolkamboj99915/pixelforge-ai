const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const source = fs.readFileSync(path.join(__dirname, '..', 'web', 'layers.js'), 'utf8');
function extractFunction(name) {
  const start = source.indexOf('function ' + name + '(');
  assert.notEqual(start, -1, 'Missing function: ' + name);
  const end = source.indexOf('\n}', start);
  assert.notEqual(end, -1, 'Could not find end of function: ' + name);
  return source.slice(start, end + 2);
}
function layoutHarness(items, selected, width = 1000, height = 800) {
  const state = { items, selected, active: selected.at(-1) || null };
  const canvas = { width, height };
  const selectedMovable = () => state.items.filter(o => state.selected.includes(o.id) && o.visible && !o.locked);
  const dollar = id => ({ value: id === 'layerOuterMargin' ? '24' : '' });
  const notify = () => {};
  return new Function('state', 'canvas', 'selectedMovable', '$', 'notify',
    extractFunction('buildLayoutPresetPreview') + '; return buildLayoutPresetPreview;'
  )(state, canvas, selectedMovable, dollar, notify);
}
function constraintHarness(items, width, height) {
  const state = { items };
  const canvas = { width, height };
  return new Function('state', 'canvas',
    extractFunction('buildResponsiveConstraintPreview') + '; return buildResponsiveConstraintPreview;'
  )(state, canvas);
}
function object(id, type, x, y, w, h, extra = {}) {
  return { id, type, x, y, w, h, visible: true, locked: false, ...extra };
}

test('all six existing page-alignment presets preserve object dimensions', () => {
  const items = [object('a', 'text', 100, 120, 100, 40), object('b', 'image', 350, 420, 200, 80)];
  const cases = [
    ['canvas-left', p => assert.deepEqual(p.positions.map(v => v.x), [0, 0])],
    ['canvas-hcenter', p => assert.deepEqual(p.positions.map(v => v.x), [450, 400])],
    ['canvas-right', p => assert.deepEqual(p.positions.map(v => v.x), [900, 800])],
    ['canvas-top', p => assert.deepEqual(p.positions.map(v => v.y), [0, 0])],
    ['canvas-vcenter', p => assert.deepEqual(p.positions.map(v => v.y), [380, 360])],
    ['canvas-bottom', p => assert.deepEqual(p.positions.map(v => v.y), [760, 720])]
  ];
  for (const [mode, verify] of cases) {
    const preview = layoutHarness(items, ['a', 'b'])(mode);
    assert.ok(preview, mode + ' preview should be created');
    verify(preview);
    assert.deepEqual(preview.positions.map(v => [v.w, v.h]), [[100, 40], [200, 80]]);
  }
});

test('page-alignment presets require two visible unlocked objects', () => {
  const items = [object('a', 'text', 10, 10, 20, 20), object('b', 'table', 40, 40, 30, 30, { locked: true }), object('c', 'image', 70, 70, 30, 30, { visible: false })];
  assert.equal(layoutHarness(items, ['a', 'b', 'c'])('canvas-left'), null);
});

test('fixed margins preserve margins and group spacing when canvas grows and shrinks', () => {
  const constraint = { id: 'g1', mode: 'fixed', scale: false, baseWidth: 1000, baseHeight: 800,
    anchorX: 'left', anchorY: 'top', marginLeft: 50, marginRight: 600, marginTop: 40, marginBottom: 650,
    xRatio: .05, yRatio: .05, items: [{ id: 'a', x: 50, y: 40, w: 100, h: 50 }, { id: 'b', x: 200, y: 40, w: 100, h: 50 }] };
  const items = [object('a', 'text', 50, 40, 100, 50, { responsiveConstraint: constraint }), object('b', 'table', 200, 40, 100, 50, { responsiveConstraint: constraint })];
  const larger = constraintHarness(items, 1200, 900)();
  assert.deepEqual(larger.positions.map(p => [p.x, p.y]), [[50, 40], [200, 40]]);
  assert.equal(larger.positions[1].x - (larger.positions[0].x + larger.positions[0].w), 50);
  constraint.anchorX = 'right'; constraint.anchorY = 'bottom'; constraint.marginRight = 100; constraint.marginBottom = 80;
  const smaller = constraintHarness(items, 800, 600)();
  assert.deepEqual(smaller.positions.map(p => [p.x, p.y]), [[450, 470], [600, 470]]);
  assert.equal(smaller.positions[1].x - (smaller.positions[0].x + smaller.positions[0].w), 50);
});

test('proportional positioning works for one or multiple object types without resizing', () => {
  const c = { id: 'g2', mode: 'proportional', scale: false, baseWidth: 1000, baseHeight: 800,
    xRatio: .1, yRatio: .05, items: [{ id: 'a', x: 100, y: 40, w: 80, h: 30 }, { id: 'b', x: 220, y: 40, w: 120, h: 60 }] };
  const items = [object('a', 'image', 100, 40, 80, 30, { responsiveConstraint: c }), object('b', 'table', 220, 40, 120, 60, { responsiveConstraint: c })];
  const preview = constraintHarness(items, 800, 600)();
  assert.deepEqual(preview.positions.map(p => [p.x, p.y, p.w, p.h]), [[80, 30, 80, 30], [200, 30, 120, 60]]);
  const single = constraintHarness([items[0]], 800, 600)();
  assert.equal(single.positions.length, 1);
});

test('explicit proportional scaling resizes dimensions and internal spacing', () => {
  const c = { id: 'g3', mode: 'proportional', scale: true, baseWidth: 1000, baseHeight: 800,
    xRatio: .1, yRatio: .05, items: [{ id: 'a', x: 100, y: 40, w: 100, h: 50 }, { id: 'b', x: 250, y: 40, w: 100, h: 50 }] };
  const items = [object('a', 'text', 100, 40, 100, 50, { responsiveConstraint: c }), object('b', 'image', 250, 40, 100, 50, { responsiveConstraint: c })];
  const preview = constraintHarness(items, 2000, 1600)();
  assert.deepEqual(preview.positions.map(p => [p.x, p.y, p.w, p.h]), [[200, 80, 200, 100], [500, 80, 200, 100]]);
});

test('hidden and locked constrained objects are excluded from reflow', () => {
  const c = { id: 'g4', mode: 'fixed', scale: false, baseWidth: 1000, baseHeight: 800,
    anchorX: 'left', anchorY: 'top', marginLeft: 20, marginTop: 20,
    items: [{ id: 'a', x: 20, y: 20, w: 50, h: 30 }, { id: 'b', x: 100, y: 20, w: 50, h: 30 }, { id: 'c', x: 180, y: 20, w: 50, h: 30 }] };
  const items = [object('a', 'text', 20, 20, 50, 30, { responsiveConstraint: c }), object('b', 'image', 100, 20, 50, 30, { visible: false, responsiveConstraint: c }), object('c', 'table', 180, 20, 50, 30, { locked: true, responsiveConstraint: c })];
  const preview = constraintHarness(items, 1200, 900)();
  assert.deepEqual(preview.ids, ['a']);
});

test('applying reflow commits geometry as one undoable edit', () => {
  const items = [object('a', 'text', 10, 10, 20, 20, { responsiveConstraint: { scale: false } })];
  const preview = { positions: [{ id: 'a', x: 90, y: 70, w: 40, h: 30 }] };
  let snapshots = 0, renders = 0;
  const apply = new Function('state', 'snap', 'render', 'notify',
    'let responsiveConstraintPreview=arguments[4];' + extractFunction('applyResponsiveConstraints') + '; return () => applyResponsiveConstraints();'
  );
  apply({ items }, () => snapshots++, () => renders++, () => {}, preview)();
  assert.deepEqual([items[0].x, items[0].y, items[0].w, items[0].h], [90, 70, 20, 20]);
  assert.equal(snapshots, 1);
  assert.equal(renders, 1);
});

test('cancelling reflow leaves object geometry unchanged and creates no history entry', () => {
  const items = [object('a', 'image', 10, 20, 30, 40)];
  let snapshots = 0, renders = 0;
  const cancel = new Function('state', 'snap', 'render', 'notify',
    'let responsiveConstraintPreview=arguments[4];' + extractFunction('cancelResponsiveConstraints') + '; return () => cancelResponsiveConstraints();'
  );
  cancel({ items }, () => snapshots++, () => renders++, () => {}, { positions: [{ id: 'a', x: 100, y: 200 }] })();
  assert.deepEqual([items[0].x, items[0].y, items[0].w, items[0].h], [10, 20, 30, 40]);
  assert.equal(snapshots, 0);
  assert.equal(renders, 1);
});

test('reflow apply creates one existing layer-history snapshot and preserves undo integration', () => {
  const code = extractFunction('applyResponsiveConstraints');
  assert.match(code, /snap\(\)/);
  assert.match(code, /responsiveConstraintPreview=null/);
  assert.match(source, /\$\('layerUndo'\)\.onclick/);
  assert.match(source, /\$\('layerRedo'\)\.onclick/);
});
