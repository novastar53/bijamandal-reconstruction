import { obscures } from './k2-visibility.js';
import { Raycaster, Vector3 } from 'three';
import { entranceDirections } from './revised-k.js';

// Label anchors on the checksum-verified revised K surface in metres. Other
// approaches are quarter turns of this sector. The later 24R/S pier carvings
// and replacement courses exist only on the reference sheets.
export const jagatiViews = {
  stair: {
    title: 'Stair approach', sheet: 3,
    target: [0, 2.55, 29.6], direction: [-0.52, 0.58, 1], span: [27, 16],
    points: [
      ['7 · Upper landing', 'stairs', -1, 5.14, 23, 0],
      ['9 · Outer flank', 'base', -5.1, 4.356, 27.41, 0],
      ['8 · Pier front', 'base', -3.14, 3.28, 28.34, 0],
      ['2 · Side return', 'stairs', -6.28, 1.144, 31.25, 0],
      ['1 · Lower flight', 'stairs', 1, 0.858, 34.7, 1],
      ['12 · Paving', 'deck', 4, 5.14, 24, 1],
      ['6 · Upper flight', 'stairs', -0.1, 3.309, 27, 1],
      ['5 · Threshold', 'stairs', 0.13, 2.525, 28.45, 1],
      ['4 · Apron', 'stairs', 0.13, 2.263, 29.24, 1],
      ['3 · Landing', 'stairs', 2.4, 2.002, 31.5, 1],
    ],
  },
  platform: {
    title: 'Platform corner', sheet: 2,
    target: [-9, 2.6, 22.8], direction: [-0.75, 0.68, 1], span: [26, 18],
    points: [
      ['U · Pīṭha', 'base', -11.3, 4.447, 17],
      ['L · Jagatī', 'base', -14.2, 2.002, 20],
      ['I · Recess', 'base', -10.7, 1.1, 22.126],
      ['R · Projection', 'base', -10, 1.1, 27.732],
      ['D · Upper paving', 'deck', -5.1, 5.14, 19, 1],
      ['J · Return', 'base', -6.6, 2.527, 24.23, 1],
      ['A · Approach', 'stairs', -5, 2.002, 31, 1],
    ],
  },
  terrace: {
    title: 'Upper courses', sheet: 1,
    target: [-6, 3.60, 21.85], direction: [-1, 0.04, 0], span: [5.6, 5.25],
    points: [
      ['D · Top paving', 'deck', -5.621, 4.98, 21.85],
      ['T11 · Upper rail', 'base', -5.787, 4.66, 21.85],
      ['T10 · Eave', 'base', -6.197, 4.36, 21.85],
      ['T09 · Recess', 'base', -5.754, 4.12, 21.85],
      ['T08 · Fascia', 'base', -6.205, 3.88, 21.85],
      ['T07 · Throat', 'base', -5.935, 3.65, 21.85],
      ['T06 · Roll', 'base', -6.252, 3.32, 21.85],
      ['T05 · Fillet', 'base', -5.985, 3.08, 21.85],
      ['T04 · Hollow', 'base', -6.034, 2.88, 21.85],
      ['T03 · Toe', 'base', -6.485, 2.63, 21.85],
      ['T02 · Second riser', 'base', -6.729, 2.4, 21.85],
      ['T01 · First riser', 'base', -7.24, 2.14, 21.85],
    ],
  },
  flank: {
    title: 'Flank & return', sheet: 5,
    target: [-5.5, 3.62, 25.5], direction: [-1, 0.09, 0.37], span: [9.3, 6.1],
    points: [
      ['J · Return', 'base', -6.6, 2.527, 24.23],
      ['FC · Pier cap', 'base', -3.683, 5.2, 26.61, 1],
      ['Upper band', 'base', -4.644, 4.66, 26.61, 1],
      ['Eave', 'base', -4.899, 4.36, 26.61, 1],
      ['Fascia', 'base', -4.916, 3.88, 26.61, 1],
      ['Roll', 'base', -4.948, 3.32, 26.61, 1],
      ['Lower moulding', 'base', -5.082, 2.63, 26.61, 1],
      ['F01 · Pier foot', 'base', -5.215, 2.14, 26.61, 1],
    ],
  },
  wall: {
    title: 'Lower terrace', sheet: 7,
    target: [-14.5, 1.15, 22.2], direction: [0, 0.14, 1], span: [6, 4.2],
    points: [
      ['LP · Lower paving', 'base', -15, 1.97, 22.102],
      ['L04 · Fourth course', 'base', -15, 1.71, 22.109],
      ['L03 · Third course', 'base', -15, 1.23, 22.126],
      ['L02 · Second course', 'base', -15, 0.74, 22.163],
      ['L01 · First course', 'base', -15, 0.24, 22.234],
    ],
  },
};

// The photographed 24Y return keeps the T11 face as the projection datum.
const k2Views = structuredClone(jagatiViews);
const terrace = k2Views.terrace;
terrace.target = [-5.9, 4.04, 21.85];
terrace.span = [6.6, 6.4];
const coursePins = [
  ['TC · Crest', 5.556, 6.036], ['T11 · Upper rail', 5.556, 5.8],
  ['T10 · Eave', 5.773, 5.27], ['T09 · Recess', 5.538, 4.94],
  ['T08 · Fascia', 5.762, 4.55], ['T07 · Throat', 5.503, 4.285],
  ['T06 · Roll', 5.883, 4.02], ['T05 · Fillet', 5.547, 3.76],
  ['T04 · Hollow', 5.84, 3.526], ['T03 · Toe', 6.156, 3.2],
  ['T02 · Second riser', 6.333, 2.75], ['T01 · First riser', 6.588, 2.25],
];
terrace.points = coursePins.map(([label, west, y]) => [label, 'base', -west, y, 21.85]);
k2Views.stair.target[1] = 3.05;
k2Views.stair.points.forEach((point, i) => {
  point[3] = [6.1, 5.316, 4.24, 1.144, 0.858, 6.1, 3.926, 2.6833, 2.3417, 2][i];
});
k2Views.stair.points[8][4] = 29.6;
k2Views.platform.points.forEach((point, i) => {
  point[3] = [5.22, 2, 1.1, 1.1, 6.1, 3.15, 2][i];
});
k2Views.flank.target[1] = 4.1;
k2Views.flank.span = [10, 7.4];
k2Views.flank.points.forEach((point, i) => {
  point[3] = [3.15, 6.16, 5.62, 5.32, 4.84, 4.28, 3.4, 2.25][i];
});

const sheets = import.meta.glob('./jagati/sheet-*.jpg', { eager: true, import: 'default' });
const titles = ['Courses', 'Platform', 'Entrance', 'Carving', 'Junction', 'Profiles', 'Corners'];
const rotate = ([x, y, z], [east, south]) => [x * south + z * east, y, z * south - x * east];

function setupSheets(dialog) {
  const picker = dialog.querySelector('select');
  const img = dialog.querySelector('img');
  const zoom = dialog.querySelector('[data-zoom]');
  titles.forEach((name, i) => picker.add(new Option((i + 1) + ' · ' + name, i + 1)));
  function render() {
    img.src = sheets['./jagati/sheet-' + picker.value + '.jpg'];
    img.alt = 'Jagatī key • ' + picker.selectedOptions[0].textContent;
    img.parentElement.scrollTo(0, 0);
  }
  picker.onchange = render;
  zoom.onclick = () => {
    const enlarged = img.classList.toggle('enlarged');
    zoom.textContent = enlarged ? 'Fit' : 'Zoom';
  };
  for (const button of dialog.querySelectorAll('[data-step]')) button.onclick = () => {
    picker.selectedIndex = (picker.selectedIndex + Number(button.dataset.step) + titles.length) % titles.length;
    render();
  };
  return sheet => {
    picker.value = sheet;
    render();
    dialog.showModal();
  };
}

export function createJagatiKey(focus, invalidate) {
  const el = id => document.getElementById(id);
  const toggle = el('jagati-toggle');
  const bar = el('jagati-bar');
  const overlay = el('jagati-overlay');
  const group = el('jagati-view');
  const side = el('jagati-side');
  const open = setupSheets(el('jagati-dialog'));
  const ray = new Raycaster();
  const projected = new Vector3();
  const towards = new Vector3();
  const toolbar = document.querySelector('.stage-top');
  let views = jagatiViews;
  let labels = [];
  let active = false;
  for (const [id, view] of Object.entries(jagatiViews)) group.add(new Option(view.title, id));
  for (const direction of Object.keys(entranceDirections)) side.add(new Option(direction[0].toUpperCase() + direction.slice(1), direction));

  function frame() {
    const view = views[group.value];
    const rotation = entranceDirections[side.value];
    overlay.replaceChildren();
    labels = view.points.map(([name, layer, x, y, z, right = 0]) => {
      const tag = document.createElement('span');
      tag.className = 'jagati-tag';
      tag.textContent = name;
      const line = document.createElement('i');
      line.className = 'jagati-line';
      tag.hidden = line.hidden = true;
      overlay.append(tag, line);
      return { tag, line, layer, right, at: new Vector3(...rotate([x, y, z], rotation)) };
    });
    overlay.dataset.group = group.value;
    focus(rotate(view.target, rotation), rotate(view.direction, rotation), view.span);
  }

  function set(enabled) {
    active = enabled;
    toggle.setAttribute('aria-pressed', active);
    bar.hidden = overlay.hidden = !active;
    if (active) frame();
    else {
      overlay.replaceChildren();
      labels = [];
    }
    invalidate();
  }

  toggle.onclick = () => set(!active);
  side.onchange = group.onchange = el('jagati-fit').onclick = frame;
  el('jagati-sheets').onclick = () => open(jagatiViews[group.value].sheet);
  el('jagati-browse').onclick = () => open(1);

  function draw(camera, width, height, groups) {
    if (!active) return;
    const top = toolbar.offsetTop + toolbar.offsetHeight + 16;
    const bottom = bar.offsetTop - 15;
    const rails = [[], []];
    const solids = ['base', 'deck', 'stairs'].map(id => groups.get(id)).filter(o => o.visible);
    for (const item of labels) {
      const { at, layer, tag, line, right } = item;
      projected.copy(at).project(camera);
      const x = (projected.x + 1) * width / 2;
      const y = (1 - projected.y) * height / 2;
      let hide = !groups.get(layer).visible ||
        Math.abs(projected.z) > 1 || x < 4 || x > width - 4 || y < top - 9 || y > bottom + 9;
      if (!hide) {
        ray.setFromCamera(projected, camera);
        ray.far = towards.subVectors(at, ray.ray.origin).dot(ray.ray.direction) - 0.015;
        hide = solids.some(o => views === k2Views ? o.children.some(mesh => obscures(mesh, ray)) : ray.intersectObject(o).length > 0);
      }
      line.hidden = tag.hidden = Boolean(hide);
      if (!hide) rails[right].push({ tag, line, x, y });
    }
    // Spread crowded markers along the edge in screen order. Measure the
    // tags before writing positions to avoid layout work per annotation.
    for (const rail of rails) for (const item of rail) item.width = item.tag.offsetWidth;
    for (const [right, rail] of rails.entries()) {
      rail.sort((a, b) => a.y - b.y);
      const gap = Math.min(32, (bottom - top) / Math.max(1, rail.length - 1));
      let next = top;
      for (const [i, { tag, line, x, y, width: labelWidth }] of rail.entries()) {
        const ty = Math.min(Math.max(next, y), bottom - gap * (rail.length - i - 1));
        next = ty + gap;
        const tx = right ? width - 10 - labelWidth : 10 + labelWidth;
        tag.style[right ? 'right' : 'left'] = '10px';
        tag.style.top = ty + 'px';
        line.style.left = x + 'px';
        line.style.top = y + 'px';
        line.style.width = Math.hypot(ty - y, tx - x) + 'px';
        line.style.transform = 'rotate(' + Math.atan2(ty - y, tx - x) + 'rad)';
      }
    }
  }

  return {
    get active() { return active; },
    draw,
    hide() { if (active) set(false); },
    load(isK, initial, isK2 = false) {
      views = isK2 ? k2Views : jagatiViews;
      toggle.hidden = !isK;
      if (isK && Object.hasOwn(jagatiViews, initial)) group.value = initial;
      set(isK && (active || Object.hasOwn(jagatiViews, initial)));
    },
  };
}
