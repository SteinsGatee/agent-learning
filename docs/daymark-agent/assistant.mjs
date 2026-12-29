import { Session, ToolRegistry } from './nanobot.mjs';
import { Library, parseDraft, workDate, durationIn } from './library.mjs';
import { planDay, clock, duration, validateMeeting, validateTask } from './schedule.mjs';
import { pending, put } from './workspace.mjs';

const block = e => clock(e.start) + '–' + clock(e.end) + '　' + (e.title ?? '');
const text = { type: 'string' };
const localOnly = /(?:帮我|请|给我|立即|现在|直接)?(?:发送|发给|删除全部|转账|付款|下单|订票|上传|同步到|打开网页|访问网站|运行命令)/;
const create = /^(?:帮我|给我|请|麻烦|想要)?(?:新增|新建|安排|加入|添加|记下|加个|记个|定个|加一项|记一条)\s*(?:一条|一个|一项)?(?:任务|会议|待办|日程)?\s*[:：]?\s*/;
const cleanQuery = q => q.replace(/^(?:帮我|请|能否|我想|能不能)/, '')
  .replace(/^(?:从|在)?(?:所有|我的)?(?:资料|笔记)(?:里|中)?/, '')
  .replace(/^(?:搜索|帮我查|查找|找一找|查一下|找一下|搜一下|查查|搜|找|查)\s*/, '')
  .replace(/[?？。！]$/, '').trim();

export function localTools({ state, date, from = 0, library }) {
  const registry = new ToolRegistry();
  function tool(name, description, properties, execute) {
    registry.register({ name, description, execute,
      parameters: { type: 'object', properties, required: Object.keys(properties), additionalProperties: false } });
  }
  tool('search_notes', '按段落检索资料并返回行号', { query: text, source: text },
    ({ query, source }) => library.search(query, 4, source || null));
  tool('read_passage', '按行读取命中原文附近内容', { source: text, line: { type: 'integer' } },
    ({ source, line }) => {
      const doc = state.sources.find(s => s.id === source);
      if (!doc) return [];
      return doc.text.split('\n').flatMap((value, i) => Math.abs(i + 1 - line) <= 2 && value.trim()
        ? [{ source, line: i + 1, name: doc.name, text: value }] : []);
    });
  tool('inspect_day', '计算日程、空档和未排入原因', { day: text },
    ({ day }) => planDay(state, day, day === date ? from : 0));
  tool('collect_tasks', '提取待确认的任务与会议', { source: text },
    ({ source }) => pending(state, date, state.sources.filter(s => !source || s.id === source)));
  tool('preview_entry', '预排一项任务或会议，不写入账本', { instruction: text },
    ({ instruction }) => {
      const draft = parseDraft(instruction, date);
      if (draft.type === 'meeting') validateMeeting(draft);
      else validateTask(draft);
      const before = planDay(state, draft.date, draft.date === date ? from : 0);
      const after = planDay(put(state, draft), draft.date, draft.date === date ? from : 0);
      const displaced = before.scheduled.filter(e => !after.scheduled.some(o => o.id === e.id));
      return { draft, displaced, problems: after.problems,
        slot: after.entries.find(e => e.id === draft.id),
        reason: after.backlog.find(row => row.task.id === draft.id)?.reason };
    });
  return registry;
}

// A deterministic router deliberately keeps tools read-only. Imported text is
// presented only as evidence. Only this turn's explicit user input can route.
export function ask(question, context) {
  const { state, date, session = new Session(), library = new Library(state.sources) } = context;
  const q = question.trim();
  if (!q || q.length > 500) throw Error('请输入 1–500 字。');
  const history = session.history(6);
  const follow = /这份|这条|它的|上面|这篇|刚才|接着|上下文/.test(q);
  const last = history.length ? session.messages.at(-1)?.reference : null;
  const source = follow ? last?.source : '';
  const tools = localTools({ ...context, library });
  const calls = [];
  function run(name, args) {
    const value = tools.execute(name, args);
    calls.push({ name, label: tools.get(name).description });
    return value;
  }
  let answer;
  if (localOnly.test(q)) {
    answer = { title: '这个操作需要在其他应用里完成', text: '这里能查资料、提取待办、试排日程和整理复盘。' };
  } else if (follow && !source) {
    answer = { title: '需要先选定一份资料', text: '可以先问一个关键词，再追问“查看这条上下文”。' };
  } else if (follow && /原文|上下文|前后|展开/.test(q)) {
    const refs = run('read_passage', { source, line: last.line });
    answer = { title: '展开上一次命中的原文', text: refs[0]?.name ?? '这份资料已移除。', refs, reference: last };
  } else if (/提取|抽取|从.*(?:生成|整理).*(?:待办|任务)|待确认|未导入|笔记.*待办/.test(q)) {
    const drafts = run('collect_tasks', { source: source || '' });
    answer = { title: drafts.length ? '找到 ' + drafts.length + ' 条候选' : '没有新的候选',
      text: drafts.length ? '逐条核对内容、日期和时长，确认后才会进入日程。' : '用「- [ ]」或「TODO」在资料行首标记待办。',
      rows: drafts.slice(0, 4).map(t => t.title), action: drafts.length ? { kind: 'review', source } : null };
  } else if (create.test(q) && q.replace(create, '').length > 1 && !/怎么安排|安排得|重新安排|空档/.test(q)) {
    const proposal = run('preview_entry', { instruction: q.replace(create, '') });
    const { draft, slot, reason, displaced, problems } = proposal;
    answer = { title: slot ? '建议排在 ' + clock(slot.start) + '–' + clock(slot.end) : '当前时段排不下',
      text: draft.date + ' · ' + draft.title + (reason ? '。' + reason : ''),
      rows: [...problems, ...displaced.map(e => '将暂时挤出「' + e.title + '」')],
      action: { kind: 'edit', draft } };
  } else if (/空档|有空|空闲|空出|哪段时间|剩余时间|几分钟空/.test(q)) {
    const day = workDate(q, date), view = run('inspect_day', { day });
    const minimum = durationIn(q).duration ?? 1;
    const free = view.free.filter(s => s.end - s.start >= minimum);
    answer = { title: free.length ? '有 ' + free.length + ' 段可用时间' : '没有符合条件的连续空档',
      text: day + ' · 工作时段合计剩余 ' + duration(view.freeMinutes) + '。',
      rows: free.map(e => block(e) + duration(e.end - e.start)), action: { kind: 'date', day } };
  } else if (/复盘|完成了|总结今天|工作小结/.test(q)) {
    const day = workDate(q, date), view = run('inspect_day', { day });
    answer = { title: '已完成 ' + view.completed.length + ' 项',
      text: '已完成任务的预计用时合计 ' + duration(view.doneMinutes) + '，另有 ' +
        (view.scheduled.length + view.backlog.length) + ' 项未完成。', rows: view.completed.map(t => t.title),
      action: { kind: 'reflection', day } };
  } else if (/冲突|未排|排不下|排不上|为什么没|卡住|超期/.test(q)) {
    const day = workDate(q, date), view = run('inspect_day', { day });
    answer = { title: '有 ' + view.problems.length + ' 个冲突，' + view.backlog.length + ' 项未排入',
      text: '固定会议和锁定任务先占用时段，任务不能跨越午休或截止时间。',
      rows: [...view.problems, ...view.backlog.map(({ task, reason }) => task.title + ' · ' + reason)],
      action: { kind: 'date', day } };
  } else if (/日程|安排|计划|待办|先做|做什么|几点开会|有哪些会|排一下|要做|截止/.test(q) &&
    !/资料|笔记|查找|搜索|原文/.test(q)) {
    const day = workDate(q, date), view = run('inspect_day', { day });
    const entries = view.entries.filter(e => !['pause','done'].includes(e.type) &&
      (!/开会|有哪些会/.test(q) || e.type === 'meeting'));
    answer = { title: day + ' · ' + entries.length + ' 项安排', text: view.backlog.length
      ? '另有 ' + view.backlog.length + ' 项待调整，可继续问“哪些未排入”。'
      : '固定时段已保留，以下按时间排序。', rows: entries.slice(0, 12).map(block), action: { kind: 'date', day } };
  } else {
    const query = cleanQuery(q.replace(/这份|这篇|刚才|上面/g, ''));
    const refs = run('search_notes', { query, source: source || '' });
    answer = { title: refs.length ? '资料里有 ' + refs.length + ' 处相关内容' : '没有找到匹配的资料',
      text: refs.length ? '以下是原文片段。点开可核对来源，或追问“展开这条上下文”。'
        : '换个关键词，或先导入笔记。这里只检索工作区里的文本。', refs };
  }
  const reference = answer.reference ?? answer.refs?.[0] ?? (follow ? last : null);
  session.addMessage('user', q);
  session.addMessage('assistant', [answer.title, answer.text, ...(answer.rows ?? [])].join('\n'),
    { reference: reference ? { source: reference.source, line: reference.line } : null });
  return { ...answer, question: q, calls };
}
