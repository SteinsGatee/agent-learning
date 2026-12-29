import { layersOf, fixed } from './crew.mjs';
import { strategies } from './research.mjs';
import { icon } from './icons.mjs';

const $ = (id) => document.getElementById(id);
const namespace = 'http://www.w3.org/2000/svg';
const svg = (tag, options) => {
  const node = document.createElementNS(namespace, tag);
  for (const [key, val] of Object.entries(options)) node.setAttribute(key, val);
  return node;
};
const statusText = {
  idle: '待执行',
  wait: '等待人工签批',
  running: '运行中',
  error: '失败',
  ok: '已完成',
  cancelled: '已取消',
};

export function renderFlow(plan, room, running, showList, inspect) {
  const list = showList;
  $('structure').querySelector('span').textContent = list ? '流程图' : '列表';
  $('structure').querySelector('i').innerHTML = icon(list ? 'graph' : 'list');
  $('graph').hidden = list;
  $('outline').hidden = !list;
  const active = document.activeElement?.dataset.node;
  const waves = layersOf(plan.agents);
  const container = list ? $('outline') : $('nodes');
  const cols = waves.length + 3;
  const compact = $('pane').clientWidth < cols * 180 + 40;
  const gap = compact ? 25 : 36,
    padding = compact ? 12 : 21,
    cardH = 87;
  const width = Math.max($('pane').clientWidth, cols * 132 + (cols - 1) * gap + padding * 2);
  $('graph').classList.toggle('compactGraph', compact);
  $('graphHint').textContent =
    !list && width > $('pane').clientWidth ? '可横向滚动 · 点节点编辑' : '点节点查看产物或编辑依赖';
  const cardW = (width - padding * 2 - gap * (cols - 1)) / cols;
  const height = Math.max(386, Math.max(...waves.map((w) => w.length)) * 115 + 34);
  const x = (column) => padding + column * (cardW + gap);
  const y = (i, n = 3) => height / 2 + (i - (n - 1) / 2) * 115;
  const elements = new Map(),
    positions = {};
  const graph = $('graph'),
    edges = $('edges');
  graph.style.width = width + 'px';
  graph.style.height = height + 'px';
  edges.setAttribute('width', width);
  edges.setAttribute('height', height);
  edges.replaceChildren();
  container.replaceChildren();
  const latest = (id) => room?.trace.findLast((t) => t.id === id);
  const state = (id) => {
    if (running.has(id)) return 'running';
    if (id === 'gate' && room?.status === 'approval') return 'wait';
    return latest(id)?.status || 'idle';
  };
  function node(id, col, cy, key, description, name = fixed[id]) {
    const status = state(id);
    if (status === 'error') description = '检索未完成 · 点此修正';
    if (status === 'running') description = '正在执行';
    const el = document.createElement('button');
    el.dataset.key = key;
    el.dataset.node = id;
    el.dataset.status = status;
    el.title = name + ' · ' + description + ' · ' + statusText[status];
    el.setAttribute('aria-label', el.title);
    el.innerHTML =
      '<span class="nodehead"><i class="glyph">' +
      icon(key) +
      '</i><strong></strong>' +
      '<b aria-hidden="true" class="status ' +
      status +
      '">' +
      (status === 'ok' || status === 'error'
        ? '<i>' + icon(status === 'ok' ? 'check' : 'close') + '</i>'
        : '') +
      '</b></span><span class="nodehint"></span>';
    el.querySelector('strong').textContent = name;
    el.lastChild.textContent = description;
    if (!list)
      Object.assign(el.style, { left: x(col) + 'px', top: cy - cardH / 2 + 'px', width: cardW + 'px' });
    el.onclick = () => inspect(id);
    container.append(el);
    elements.set(id, el);
    positions[id] = { left: x(col), right: x(col) + cardW, mid: x(col) + cardW / 2, cy };
  }
  const n = waves.length + 1;
  node(
    'indexer',
    0,
    y(1),
    'indexer',
    plan.sources.length + ' 份资料' + (room?.records ? ' · ' + room.records.length + ' 段' : ''),
  );
  waves.forEach((wave, col) =>
    wave.forEach((a, i) => {
      const found = room?.finished.get(a.id);
      const count = found ? ' · ' + found.picks.length + ' 条' : '';
      const label = list && a.deps.length ? '依赖 ' + a.deps.length + ' 人' : strategies[a.kind].tool;
      node(a.id, col + 1, y(i, wave.length), a.kind, label + count, a.name);
    }),
  );
  const draft = room?.values.draft;
  node(
    'editor',
    n,
    y(0),
    'editor',
    draft ? '第 ' + (draft.revision + 1) + ' 版 · ' + draft.accepted.length + ' 条' : '合并去重',
  );
  node(
    'verification',
    n,
    y(1),
    'verification',
    draft ? '核对 ' + draft.accepted.length + ' 条原文' : '逐句核对',
  );
  node('repair', n, y(2), 'repair', draft?.revision ? '完成 ' + draft.revision + ' 次修订' : '按需退回');
  node(
    'gate',
    n + 1,
    y(1),
    'gate',
    room?.status === 'approval' ? '等待你的决定' : room?.status === 'done' ? '已批准' : '签批检查点',
  );
  node('delivery', n + 1, y(2), 'delivery', room?.status === 'done' ? '可下载 Markdown' : 'Markdown · 脚注');
  if (active && elements.has(active)) elements.get(active).focus({ preventScroll: true });
  if (list) return;
  // Paths are measured in the same coordinate space as the buttons. Connect
  // joins through the gap between columns, with a separate return channel.
  const defs = svg('defs', {});
  edges.append(defs);
  const colors = { normal: '#9eabc0', good: '#70b6a6', return: '#deb168', wait: '#9784e0' };
  for (const [name, color] of Object.entries(colors)) {
    const marker = svg('marker', {
      id: 'tip-' + name,
      viewBox: '0 0 8 8',
      refX: 7.3,
      refY: 4,
      markerWidth: 5.5,
      markerHeight: 5.5,
      orient: 'auto',
    });
    marker.append(svg('path', { fill: color, d: 'M 0 0 L 8 4 0 8 Z' }));
    defs.append(marker);
  }
  function path(d, label, broken) {
    edges.append(
      svg('path', {
        d,
        fill: 'none',
        stroke: colors[label],
        'stroke-width': 1.65,
        'stroke-dasharray': broken ? '5 4' : 'none',
        'stroke-linecap': 'round',
        'marker-end': 'url(#tip-' + label + ')',
      }),
    );
  }
  function wire(from, to, offset = 0) {
    const a = positions[from],
      b = { ...positions[to], cy: positions[to].cy + offset };
    const label = state(to) === 'wait' ? 'wait' : state(from) === 'ok' ? 'good' : 'normal';
    let d;
    if (b.left - a.right > gap + 1) {
      // Long dependencies are routed above intermediate columns.
      const track = height / 2 - (Math.max(...waves.map((w) => w.length), 3) - 1) * 57.5 - cardH / 2 - 12;
      d =
        'M ' +
        a.right +
        ' ' +
        a.cy +
        ' H ' +
        (a.right + 12) +
        ' V ' +
        track +
        ' H ' +
        (b.left - 13) +
        ' V ' +
        b.cy +
        ' H ' +
        (b.left - 2);
    } else {
      const mid = (a.right + b.left) / 2;
      d =
        'M ' +
        a.right +
        ' ' +
        a.cy +
        ' C ' +
        (mid + 8) +
        ' ' +
        a.cy +
        ' ' +
        (mid - 8) +
        ' ' +
        b.cy +
        ' ' +
        (b.left - 2) +
        ' ' +
        b.cy;
    }
    path(d, label);
  }
  for (const a of plan.agents) {
    for (const parent of a.deps.length ? a.deps : ['indexer']) wire(parent, a.id);
  }
  const terminal = plan.agents
    .filter((a) => !plan.agents.some((other) => other.deps.includes(a.id)))
    .sort((a, b) => positions[a.id].cy - positions[b.id].cy);
  terminal.forEach((a, i) =>
    wire(a.id, 'editor', (i - (terminal.length - 1) / 2) * Math.min(21, 64 / terminal.length)),
  );
  const middle = positions.editor.mid;
  const vertical = (cx, y1, y2, label, broken = false) =>
    path('M ' + cx + ' ' + y1 + ' V ' + y2, label, broken);
  vertical(middle, y(0) + cardH / 2, y(1) - cardH / 2 - 2, state('editor') === 'ok' ? 'good' : 'normal');
  vertical(middle - 12, y(1) + cardH / 2, y(2) - cardH / 2 - 2, 'return', true);
  vertical(middle + 12, y(2) - cardH / 2, y(1) + cardH / 2 + 2, 'return', true);
  wire('verification', 'gate');
  vertical(
    positions.gate.mid,
    y(1) + cardH / 2,
    y(2) - cardH / 2 - 2,
    state('delivery') === 'ok' ? 'good' : 'normal',
  );
  const elbow = positions.gate.left - gap / 2;
  path(
    'M ' +
      (positions.gate.left + 20) +
      ' ' +
      (y(1) + cardH / 2) +
      ' Q ' +
      (positions.gate.left + 20) +
      ' ' +
      (y(1) + 56) +
      ' ' +
      elbow +
      ' ' +
      (y(1) + 56) +
      ' V ' +
      y(2) +
      ' H ' +
      (positions.repair.right + 2),
    'return',
    true,
  );
}
