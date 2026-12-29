import { defaultHours, validateHours, validateTask, validateMeeting, validDate, clock, shift, planDay } from './schedule.mjs';
import { newId, extract } from './library.mjs';

export function blank() {
  return { version: 1, hours: defaultHours(), sources: [], tasks: [], meetings: [], reflections: [] };
}

export function example(date) {
  const result = blank();
  result.sources = [
    { id: 'coast', name: '沿岸书展 · 策划纪要.md', kind: '笔记', text:
`# 沿岸书展
本期主题是「海风经过的纸页」，主视觉用松绿和陶土橙。
海报印刷用 A2，出血 3 mm，需交付 CMYK 的 PDF 文件。
- [ ] 补齐展陈清单 30分钟
- [ ] 11:00 前 整理书展主视觉提案 60分钟 #重要
- [ ] 10:30-11:00 书展策划晨会
- [ ] 16:00 前 确认海报印刷参数 30分钟
- [ ] 更新参展书单 45分钟
## 备忘
东厅入口放一本留言册，展签用可替换纸卡。` },
    { id: 'design', name: '工作室 · 访谈计划.md', kind: '笔记', text:
`# 第四期访谈
采访对象是独立装帧师。留意材料选择和书脊的手感。
- [ ] 整理设计师访谈提纲 90分钟 #重要
- [ ] 14:30-15:15 访谈选题讨论
- [ ] 访谈录音转写校对 60分钟
下周核对录音授权，发布前给受访人确认。` },
    { id: 'weekly', name: '个人周记.txt', kind: '笔记', text:
`本周想给阅读和散步留出完整时间。
- [ ] 整理本周阅读摘录 45分钟 #可延后
摄影练习选题：雨天街角和旧店招牌。
TODO: 明天 11:00 前 更新周末散步路线 30分钟` },
  ];
  for (const item of extract(result.sources, date).slice(0, -1)) {
    if (item.title === '补齐展陈清单') { item.done = date; item.slot = 540; }
    if (item.title === '访谈录音转写校对') item.pin = 930;
    result[item.type === 'task' ? 'tasks' : 'meetings'].push(item);
  }
  return result;
}

export function freshTask(date) {
  return { type: 'task', id: newId(), title: '', date, duration: 30, priority: 2,
    due: '', pin: null, done: null, slot: null, origin: null };
}

export function validateWorkspace(state) {
  if (state?.version !== 1 || !['sources','tasks','meetings','reflections'].every(k => Array.isArray(state[k]))) {
    throw Error('请选择 Daymark 工作区备份。');
  }
  validateHours(state.hours);
  const ids = new Set(['lunch']);
  function take(record) {
    if (typeof record?.id !== 'string' || !/^[a-z0-9._-]{1,80}$/i.test(record.id) || ids.has(record.id)) {
      throw Error('数据含有无效或重复编号。');
    }
    ids.add(record.id);
  }
  const lengths = new Map();
  let total = 0;
  for (const s of state.sources) {
    take(s);
    if (typeof s.name !== 'string' || !s.name.trim() || typeof s.text !== 'string'
      || !s.text.trim() || typeof s.kind !== 'string') throw Error('资料的名称或正文无效。');
    total += s.text.length;
    lengths.set(s.id, s.text.split('\n').length);
  }
  if (total > 400_000) throw Error('当前资料合计超过 40 万字，请按项目拆分导入。');
  for (const [records, type] of [[state.tasks, 'task'], [state.meetings, 'meeting']]) {
    for (const item of records) {
      take(item);
      if (item.type !== type || typeof item.title !== 'string') throw Error('任务或会议类型无效。');
      if (item.origin && (!lengths.has(item.origin.source) || !Number.isInteger(item.origin.line) ||
          item.origin.line < 1 || item.origin.line > lengths.get(item.origin.source))) throw Error('资料引用失效。');
      if (type === 'meeting') validateMeeting(item);
      else {
        if (typeof item.due !== 'string' || (item.done != null && !validDate(item.done))) throw Error('任务日期无效。');
        validateTask(item);
      }
    }
  }
  for (const item of state.reflections) {
    if (!validDate(item?.date) || typeof item.text !== 'string') throw Error('复盘记录格式不完整。');
  }
  return state;
}

export function put(state, item) {
  const collection = item.type === 'task' ? 'tasks' : 'meetings';
  const old = state[collection];
  const next = old.some(o => o.id === item.id) ? old.map(o => o.id === item.id ? item : o) : [...old, item];
  return { ...state, [collection]: next };
}

// A historical answer is a proposal, not a snapshot to restore. An accepted
// task can have been edited, completed or converted into a meeting since then.
export function entryForDraft(state, draft) {
  return state.tasks.find(t => t.id === draft.id) ??
    state.meetings.find(t => t.id === draft.id) ?? draft;
}

export function reviewBatch(state, proposals) {
  const next = proposals.reduce((s, t) => put(s, entryForDraft(state, t)), state);
  validateWorkspace(next);
  const conflicts = [];
  const dates = new Set(proposals.filter(p => p.type === 'meeting' || p.pin != null).map(p => p.date));
  for (const date of [...dates].sort()) {
    const existing = planDay(state,date).problems;
    for (const problem of planDay(next,date).problems) {
      const i = existing.indexOf(problem);
      if (i >= 0) existing.splice(i,1);
      else conflicts.push(date + ' · ' + problem);
    }
  }
  return { next, conflicts };
}

export function pending(state, date, sources = state.sources) {
  const existing = new Set([...state.tasks, ...state.meetings].filter(t => t.origin)
    .map(t => t.origin.source + '/' + t.origin.line));
  return extract(sources, date).filter(t => !existing.has(t.origin.source + '/' + t.origin.line));
}

export function removeSource(state, source) {
  const detach = t => t.origin?.source === source ? { ...t, origin: null } : t;
  return { ...state, sources: state.sources.filter(s => s.id !== source),
    tasks: state.tasks.map(detach), meetings: state.meetings.map(detach) };
}

export function toggleDone(state, item, plan) {
  const existing = plan.entries.find(t => t.id === item.id);
  return put(state, { ...item, done: item.done ? null : plan.date,
    slot: item.done ? null : existing?.start ?? null });
}

// iCalendar civil times are deliberately floating, with no fixed UTC offset.
// No attendees, external addresses, notebook contents or invitation method.
function stamp(date, at) {
  const day = at === 1440 ? shift(date, 1) : date;
  return day.replaceAll('-', '') + 'T' + clock(at % 1440).replace(':', '') + '00';
}
const escapeText = text => text.replaceAll('\\', '\\\\').replace(/\r?\n|\r/g, '\\n')
  .replaceAll(',', '\\,').replaceAll(';', '\\;');

function fold(raw) {
  const encoder = new TextEncoder();
  let count = 0, result = '';
  for (const ch of raw) {
    const n = encoder.encode(ch).byteLength;
    if (count + n > 75) { result += '\r\n '; count = 1; }
    result += ch;
    count += n;
  }
  return result;
}

export function calendar(plan, now = new Date()) {
  if (plan.problems.length) throw Error('请先解决冲突，再导出日历。');
  const entries = plan.entries.filter(e => !['pause','done'].includes(e.type));
  if (!entries.length) throw Error('当天没有可导出的待办或会议。');
  const lines = ['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//Daymark//Planner 1//ZH','CALSCALE:GREGORIAN'];
  const utc = now.toISOString().replace(/[-:]/g, '').replace(/\.\d+Z$/, 'Z');
  for (const item of entries) lines.push('BEGIN:VEVENT', 'UID:' + item.id + '@daymark.local',
    'DTSTAMP:' + utc, 'DTSTART:' + stamp(plan.date, item.start), 'DTEND:' + stamp(plan.date, item.end),
    'SUMMARY:' + escapeText(item.title), 'END:VEVENT');
  lines.push('END:VCALENDAR');
  return lines.map(fold).join('\r\n') + '\r\n';
}
