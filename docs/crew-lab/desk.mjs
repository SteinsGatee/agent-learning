import { Newsroom, replay, validate, fixed } from './crew.mjs';
import { strategies, ref } from './research.mjs';
import { storefront, playtest } from './examples.mjs';
import { icon } from './icons.mjs';
import { renderFlow } from './flow.mjs';

const $ = (id) => document.getElementById(id);
const make = (tag, body = '', className = '') => {
  const el = document.createElement(tag);
  el.textContent = body;
  if (className) el.className = className;
  return el;
};
function button(label, fn, cls = '') {
  const el = make('button', label, cls);
  el.onclick = fn;
  return el;
}
function glyph(name) {
  const el = make('i');
  el.innerHTML = icon(name);
  return el;
}
function save(file, text, type) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = make('a');
  a.href = url;
  a.download = file;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
let plan = storefront(),
  room = null,
  busy = false,
  showList = matchMedia('(max-width:730px)').matches,
  expanded = false;
const running = new Set();
const desktop = matchMedia('(min-width:1011px)');
matchMedia('(max-width:730px)').addEventListener('change', (e) => {
  showList = e.matches;
  scene();
});
const states = {
  idle: '待运行',
  running: '运行中',
  approval: '待签批',
  done: '已交付',
  error: '需修正',
  cancelled: '已取消',
  updating: '修订中',
};
const sampleName = (label) => ($('samplesOpen').querySelector('span').textContent = label);
const agentById = (id) => plan.agents.find((a) => a.id === id);
const shown = (id, visible) => ($(id).hidden = !visible);
function notice(message = '', error = false) {
  $('notice').textContent = message;
  $('notice').classList.toggle('danger', error);
  shown('notice', !!message);
}
function modalError(id, message = '') {
  $(id).querySelector('.error').textContent = message;
}
function show(id) {
  if ($(id).querySelector('.error')) modalError(id);
  if (!$(id).open) $(id).showModal();
}
function scene() {
  renderFlow(plan, room, running, showList, inspect);
}
new ResizeObserver(scene).observe($('pane'));
$('structure').onclick = () => {
  showList = !showList;
  scene();
};

function controls() {
  const state = busy ? 'running' : room?.status || 'idle';
  $('topic').textContent = plan.topic;
  $('concurrency').value = plan.concurrency;
  $('roleCount').textContent = plan.agents.length + ' 位分析员';
  $('state').textContent = states[state];
  $('state').className = 'tag ' + state;
  $('draftTitle').querySelector('span').textContent = state === 'done' ? '已签批简报' : '简报草稿';
  for (const id of ['addAgent', 'samplesOpen', 'rename', 'sourcesOpen', 'concurrency', 'importBundle'])
    $(id).disabled = busy;
  $('addAgent').disabled = busy || plan.agents.length >= 6;
  const run = $('run');
  run.querySelector('i').innerHTML = icon(busy ? 'stop' : room ? 'retry' : 'play');
  run.querySelector('span').textContent = busy ? '取消运行' : room ? '重新运行' : '运行工作流';
  run.classList.toggle('cancel', busy);
  $('trace').disabled = busy || !room?.trace.length;
  $('saveBundle').disabled = busy || !['approval', 'done'].includes(state);
  shown('reviewActions', state === 'approval');
  shown('downloadActions', state === 'done');
}
function traceView() {
  const timeline = $('timeline');
  timeline.replaceChildren();
  const traces = (room?.trace || []).slice().sort((a, b) => a.start_ms - b.start_ms);
  const total = traces.reduce((s, t) => t.duration_ms + s, 0);
  $('elapsed').textContent = traces.length
    ? traces.length + ' 次 · 节点累计 ' + total.toFixed(1) + ' ms'
    : '';
  if (!traces.length) {
    timeline.append(
      make('p', busy ? '正在调度分析任务…' : '启动工作流后显示各节点的真实执行耗时。', 'small'),
    );
    shown('allEvents', false);
    return;
  }
  const end = Math.max(1, ...traces.map((t) => t.start_ms + t.duration_ms));
  for (const t of traces.slice(0, expanded ? traces.length : 4)) {
    const line = make('div', '', 'log' + (t.status === 'ok' ? '' : ' failed'));
    line.dataset.key = agentById(t.id)?.kind || t.id;
    line.title = t.name + ' · ' + t.tool + ' · ' + t.summary + ' · 开始 ' + t.start_ms + ' ms';
    const bar = make('i');
    bar.style.setProperty('--left', 'min(calc(100% - 3px), ' + (t.start_ms * 100) / end + '%)');
    bar.style.setProperty('--width', (t.duration_ms * 100) / end + '%');
    line.append(make('span', t.name), bar, make('small', t.duration_ms.toFixed(2) + ' ms'));
    timeline.append(line);
  }
  shown('allEvents', traces.length > 4);
  $('allEvents').textContent = expanded ? '收起记录' : '查看全部 ' + traces.length + ' 次执行';
  $('allEvents').setAttribute('aria-expanded', String(expanded));
}
$('allEvents').onclick = () => {
  expanded = !expanded;
  traceView();
};
$('trace').onclick = () => save('crew-trace.jsonl', room.jsonl(), 'application/x-ndjson');

function openSource(record) {
  const source = plan.sources[record.doc];
  $('sourceName').textContent = source.name;
  $('refInfo').textContent = ref(record) + ' · 第 ' + (record.offset + 1) + ' 列起，已高亮引用原文。';
  const view = $('sourceLines');
  view.replaceChildren();
  const lines = source.text.replace(/\r\n?/g, '\n').split('\n');
  let highlighted = null;
  for (let i = Math.max(0, record.line - 7); i < Math.min(lines.length, record.line + 6); i++) {
    const raw = lines[i],
      el = make('div', '', 'lineItem'),
      span = make('span');
    if (i + 1 === record.line) {
      highlighted = el;
      span.append(
        raw.slice(0, record.offset),
        make('mark', record.text),
        raw.slice(record.offset + record.text.length),
      );
    } else span.textContent = raw;
    el.append(make('small', String(i + 1)), span);
    view.append(el);
  }
  show('source');
  if (highlighted) view.scrollTop = highlighted.offsetTop - view.offsetTop - view.clientHeight / 2;
}
function excerpt(p) {
  const el = make('div', '', 'excerpt');
  const anchor = button(ref(p), () => openSource(p), 'citation');
  anchor.title = plan.sources[p.doc].name + ' · 查看第 ' + p.line + ' 行';
  el.append(make('span', p.text), anchor);
  return el;
}
function fillOutput() {
  const output = $('output');
  output.replaceChildren();
  const state = busy ? 'running' : room?.status || 'idle';
  if (!['approval', 'done'].includes(state)) {
    const descriptions = {
      idle: ['graph', '准备好运行', '配置已更新。运行后，简报和原文引用将在这里显示。'],
      running: ['pulse', '正在核对本地资料', '等所有分析员交出证据，再进入撰稿与审校。'],
      error: ['error', '有节点未完成', room?.message],
      cancelled: ['stop', '运行已取消', '资料与编排已保留。点击重新运行即可开始新任务。'],
    };
    const [symbol, title, description] = descriptions[state];
    const card = make('div', '', 'empty');
    card.append(glyph(symbol), make('h3', title), make('p', description));
    if (state === 'error') {
      for (const id of Object.keys(room.failures)) {
        const agent = agentById(id);
        if (agent) card.append(button('调整「' + agent.name + '」并重试', () => editRole(id), 'primary'));
      }
      if (!Object.keys(room.failures).some(agentById))
        card.append(button('查看资料', () => editSources(), 'primary'));
    }
    output.append(card);
    return;
  }

  const { draft } = room.values;
  output.append(
    make(
      'p',
      '第 ' +
        (draft.revision + 1) +
        ' 版 · ' +
        draft.accepted.length +
        ' 条摘录 · ' +
        draft.disputes.length +
        ' 组待核',
      'stats',
    ),
  );
  for (const conflict of draft.disputes) {
    const panel = make('section', '', 'conflict'),
      title = make('h3', '数字不同，已单独列出');
    title.prepend(glyph('error'));
    panel.append(title);
    for (const hit of conflict.items) panel.append(excerpt(hit));
    output.append(panel);
  }
  for (const role of plan.agents) {
    const selected = draft.accepted.filter((row) => row.owner === role.id);
    if (!selected.length) continue;
    const panel = make('section', '', 'section'),
      title = make('h3', role.name);
    title.prepend(glyph(role.kind));
    panel.dataset.key = role.kind;
    panel.append(title, ...selected.map(excerpt));
    output.append(panel);
  }
  if (draft.notes.length) {
    output.append(make('h3', '人工审阅意见'));
    for (const note of draft.notes) output.append(make('p', note, 'comment'));
  }
}
function draw() {
  controls();
  scene();
  fillOutput();
  traceView();
}
function event(t) {
  if (t.status === 'running') running.add(t.id);
  else running.delete(t.id);
  scene();
  traceView();
}
function replacePlan(next) {
  validate(next);
  plan = next;
  room = null;
  expanded = false;
  running.clear();
  notice();
  draw();
}
async function perform(work, bringIntoView = true) {
  if (busy) return;
  busy = true;
  notice();
  draw();
  try {
    await work();
  } catch (error) {
    notice(error.message, true);
  } finally {
    busy = false;
    running.clear();
    draw();
    if (bringIntoView && !desktop.matches && room && ['approval', 'error', 'done'].includes(room.status))
      $('draftTitle').scrollIntoView({ block: 'nearest' });
  }
}
async function start(bringIntoView = true) {
  if (busy) return;
  room = new Newsroom(plan, { onEvent: event });
  expanded = false;
  await perform(() => room.start(), bringIntoView);
}
$('run').onclick = () => (busy ? room?.cancel() : start());
$('concurrency').onchange = () => replacePlan({ ...plan, concurrency: Number($('concurrency').value) });
$('guideOpen').onclick = () => show('guide');
$('samplesOpen').onclick = () => show('samples');
for (const [id, sample, label] of [
  ['storefront', storefront, '电商示例'],
  ['playtest', playtest, '游戏示例'],
]) {
  $(id).onclick = () => {
    $('samples').close();
    sampleName(label);
    replacePlan(sample());
    start();
  };
}
$('blank').onclick = () => {
  $('samples').close();
  editSources(true);
};

let editing = null,
  docIndex = 0;
function tabs() {
  const list = $('fileTabs');
  list.replaceChildren();
  for (const [i, file] of editing.sources.entries()) {
    const b = button(i + 1 + '. ' + (file.name || '未命名资料'), () => {
      docIndex = i;
      tabs();
    });
    b.setAttribute('aria-pressed', i === docIndex);
    list.append(b);
  }
  $('docTitle').value = editing.sources[docIndex].name;
  $('bodyInput').value = editing.sources[docIndex].text;
  $('deleteDoc').disabled = editing.sources.length === 1;
  size();
}
function size() {
  const total = editing.sources.reduce((n, f) => n + f.text.length, 0);
  $('size').textContent =
    '共 ' +
    editing.sources.length +
    ' 份，' +
    total.toLocaleString('zh-CN') +
    ' 字符。最多 12 份 UTF-8 Markdown 或文本，合计 32 万字符。';
}
function editSources(blank = false) {
  if (busy) return;
  editing = blank
    ? {
        topic: '',
        concurrency: 3,
        sources: [{ name: '资料 1.txt', text: '' }],
        agents: [
          {
            id: 'a1',
            name: '主题研究员',
            kind: 'facts',
            doc: null,
            limit: 3,
            deps: [],
            required: '',
            query: '',
          },
        ],
      }
    : structuredClone(plan);
  $('titleInput').value = editing.topic;
  docIndex = 0;
  tabs();
  show('sources');
}
$('sourcesOpen').onclick = () => editSources();
$('rename').onclick = () => {
  editSources();
  $('titleInput').select();
};
$('docTitle').oninput = (e) => {
  editing.sources[docIndex].name = e.target.value;
  $('fileTabs').children[docIndex].textContent = docIndex + 1 + '. ' + e.target.value;
};
$('bodyInput').oninput = (e) => {
  editing.sources[docIndex].text = e.target.value;
  size();
};
function addFiles(files) {
  if (editing.sources.length === 1 && !editing.sources[0].text.trim() && files[0].text) editing.sources.pop();
  if (editing.sources.length + files.length > 12) {
    modalError('sources', '最多导入 12 份资料。');
    return;
  }
  editing.sources.push(...files);
  docIndex = editing.sources.length - 1;
  tabs();
  modalError('sources');
}
$('appendText').onclick = () => {
  addFiles([{ name: '资料 ' + (editing.sources.length + 1) + '.txt', text: '' }]);
  $('bodyInput').focus();
};
$('appendFiles').onclick = () => $('files').click();
$('files').onchange = async (e) => {
  const files = [...e.target.files];
  e.target.value = '';
  if (!files.length) return;
  try {
    if (files.length > 12 || files.reduce((sum, f) => sum + f.size, 0) > 1280000)
      throw Error('请将资料分批导入，每次最多 12 份、32 万字符。');
    const loaded = await Promise.all(files.map(async (f) => ({ name: f.name, text: await f.text() })));
    addFiles(loaded);
  } catch (error) {
    modalError('sources', error.message);
  }
};
$('deleteDoc').onclick = () => {
  const consumer = editing.agents.find((a) => a.doc === docIndex);
  if (consumer)
    return modalError('sources', '「' + consumer.name + '」仅检索这份资料。请先修改它的资料范围。');
  for (const a of editing.agents) if (a.doc > docIndex) a.doc--;
  editing.sources.splice(docIndex, 1);
  docIndex = Math.max(0, docIndex - 1);
  tabs();
  modalError('sources');
};
$('saveSources').onclick = () => {
  try {
    editing.topic = $('titleInput').value.trim();
    replacePlan(editing);
    sampleName('自定义');
    $('sources').close();
    start();
  } catch (error) {
    modalError('sources', error.message);
  }
};

let activeId;
for (const [id, tool] of Object.entries(strategies)) $('kind').add(new Option(tool.label, id));
$('kind').onchange = () => {
  $('strategyHint').textContent = strategies[$('kind').value].hint;
};
function editRole(id) {
  if (busy) return;
  activeId = id;
  const editing = !!id,
    failed = id && room?.failures[id];
  const a = agentById(id) || {
    name: '新分析员',
    query: '',
    required: '',
    kind: 'facts',
    doc: null,
    limit: 2,
    deps: [],
  };
  $('roleTitle').textContent = failed ? '修改失败节点' : editing ? '角色与工具' : '添加分析角色';
  $('saveRole').textContent = failed ? '修正并重试' : editing ? '保存修改' : '添加角色';
  $('agentName').value = a.name;
  $('agentName').disabled = !!failed;
  $('kind').value = a.kind;
  $('kind').onchange();
  $('query').value = a.query;
  $('required').value = a.required;
  $('limit').value = a.limit;
  $('docSelect').replaceChildren(new Option('全部资料', ''));
  plan.sources.forEach((f, i) => $('docSelect').add(new Option(f.name, String(i))));
  $('docSelect').value = a.doc ?? '';
  $('dependencies').replaceChildren();
  for (const other of plan.agents.filter((x) => x.id !== id)) {
    const label = make('label', other.name),
      box = make('input');
    box.type = 'checkbox';
    box.value = other.id;
    box.checked = a.deps.includes(other.id);
    label.prepend(box);
    $('dependencies').append(label);
  }
  $('depends').disabled = !!failed;
  shown('depends', !!$('dependencies').childNodes.length);
  shown('deleteAgent', editing && plan.agents.length > 1);
  const found = room?.finished.get(id);
  $('picks').replaceChildren();
  if (found) {
    if (found.promoted)
      $('picks').append(
        make(
          'p',
          '工作包保留了 ' +
            room.rankLog[id].model +
            ' 的优先引文选择 ' +
            found.promoted +
            '。本页按记录重放，未重新调用模型。',
        ),
      );
    $('picks').append(
      make('h3', '本轮产物'),
      make(
        'p',
        '已检索 ' +
          found.scanned +
          ' 条，参考上游 ' +
          found.inherited +
          ' 条，匹配 ' +
          found.matches +
          ' 条。',
      ),
      ...found.picks.map(excerpt),
    );
  }
  show('role');
  if (failed) modalError('role', failed);
}
$('addAgent').onclick = () => editRole(null);
$('deleteAgent').onclick = () => {
  const consumer = plan.agents.find((a) => a.deps.includes(activeId));
  if (consumer) return modalError('role', '请先移除「' + consumer.name + '」对该角色的依赖。');
  replacePlan({ ...plan, agents: plan.agents.filter((a) => a.id !== activeId) });
  sampleName('自定义');
  $('role').close();
};
$('saveRole').onclick = async () => {
  const id = activeId || 'a' + (Math.max(...plan.agents.map((a) => Number(a.id.slice(1)))) + 1);
  const patch = {
    name: $('agentName').value.trim(),
    id,
    kind: $('kind').value,
    query: $('query').value.trim(),
    required: $('required').value.trim(),
    limit: Number($('limit').value),
    doc: $('docSelect').value === '' ? null : Number($('docSelect').value),
    deps: [...$('dependencies').querySelectorAll('input:checked')].map((el) => el.value),
  };
  const next = structuredClone(plan);
  if (!activeId) next.agents.push(patch);
  else next.agents[next.agents.findIndex((a) => a.id === id)] = patch;
  try {
    validate(next);
  } catch (error) {
    modalError('role', error.message);
    return;
  }
  $('role').close();
  if (room?.failures[id]) {
    plan = next;
    await perform(() => room.retry({ [id]: patch }));
  } else replacePlan(next);
  sampleName('自定义');
};
function inspect(id) {
  if (busy) return;
  if (id === 'indexer') return editSources();
  if (agentById(id)) return editRole(id);
  const explanations = {
    editor: '汇合全部角色的证据，按编排顺序去除相同句子。每条摘录保留源文件、行号和偏移量。',
    verification: '回查每段原文，并比较同名同单位的数字。数字不一致时触发修订，另列不同来源。',
    repair: '机器审校会将口径冲突移到待核实区域。人工退回时移除所选摘录，保留审阅意见，再送审。',
    gate: 'LangGraph 在此暂停。你可以退回删改，也可以批准当前版本。关闭或刷新页面前可保存工作包。',
    delivery: '批准后可下载 Markdown 简报。文末脚注标明原文件、行号和起始列。',
  };
  $('inspectTitle').textContent = fixed[id];
  const panel = $('inspection');
  panel.replaceChildren(make('p', explanations[id]));
  const history = room?.trace.filter((t) => t.id === id) || [];
  if (history.length) {
    panel.append(make('h3', '执行记录'));
    for (const t of history) panel.append(make('p', t.summary + ' · ' + t.duration_ms.toFixed(2) + ' ms'));
  }
  if (id === 'gate' && room?.status === 'approval')
    panel.append(
      button(
        '查看待签批草稿',
        () => {
          $('inspect').close();
          $('draftTitle').scrollIntoView({ block: 'center' });
        },
        'primary',
      ),
    );
  if (id === 'delivery' && room?.values.markdown)
    panel.append(button('下载 Markdown', () => $('download').click(), 'primary'));
  show('inspect');
}

$('reject').onclick = () => {
  $('removals').replaceChildren();
  for (const p of room.values.draft.accepted) {
    const label = make('label', p.text, 'removeLine'),
      check = make('input');
    check.type = 'checkbox';
    check.value = p.id;
    label.prepend(check);
    $('removals').append(label);
  }
  $('note').value = '';
  show('request');
};
$('submitReturn').onclick = async () => {
  const remove = [...$('removals').querySelectorAll('input:checked')].map((el) => el.value);
  const note = $('note').value.trim();
  if (!note && !remove.length) return modalError('request', '请至少勾选一条摘录，或填写审阅意见。');
  if (remove.length === room.values.draft.accepted.length && !room.values.draft.disputes.length)
    return modalError('request', '请至少保留一项证据。');
  $('request').close();
  await perform(() => room.decide({ type: 'return', remove, note }));
};
$('approve').onclick = () => perform(() => room.decide({ type: 'approve' }));
$('copy').onclick = async () => {
  try {
    await navigator.clipboard.writeText(room.values.markdown);
    notice('已复制 Markdown 简报。');
  } catch {
    notice('无法写入剪贴板。可以使用下载 Markdown。', true);
  }
};
$('download').onclick = () => save('brief.md', room.values.markdown, 'text/markdown');
$('saveBundle').onclick = () => {
  save('newsroom.crew.json', JSON.stringify(room.record(), null, 2), 'application/json');
  notice('工作包包含原始资料、角色和审阅记录。请保存在合适的位置。');
};
$('importBundle').onclick = () => $('bundle').click();
$('bundle').onchange = async (e) => {
  const file = e.target.files[0];
  e.target.value = '';
  if (!file) return;
  await perform(async () => {
    if (file.size > 8 * 1024 * 1024) throw Error('工作包超过 8 MB。');
    const record = JSON.parse(await file.text());
    if (record.format === 'shelf-pilot/review-v1') {
      // Imported review material must pass through a new graph and a fresh human gate.
      validate(record.plan);
      plan = record.plan;
      room = new Newsroom(plan, { onEvent: event });
      expanded = false;
      sampleName('经营复盘');
      draw();
      await room.start();
      if (room.status === 'approval') notice('已核查 Shelf Pilot 的三份汇总材料。请检查引文后再签批。');
      return;
    }
    if (record.format !== 'crew-lab/v1') throw Error('请选择 Crew Lab 工作包或 Shelf Pilot 审校包。');
    validate(record.plan);
    const { session, matches } = await replay(record, {
      onEvent: event,
      onSession: (s) => {
        room = s;
        plan = s.plan;
        sampleName('工作包');
        draw();
      },
    });
    room = session;
    const ranked = Object.keys(session.rankLog).length;
    notice(
      matches
        ? '重放完成，草稿与工作包一致。' +
            (ranked ? '已复用 ' + ranked + ' 条本机模型选择。' : '') +
            '请重新审阅后签批。'
        : '本次重算结果与工作包有差异，请核对引文和修订记录。',
      !matches,
    );
  });
};
start(false);
