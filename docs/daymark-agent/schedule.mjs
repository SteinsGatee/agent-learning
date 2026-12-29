// Calendar dates are local civil dates; times are minutes after midnight.
// Spans use [start, end). Touching appointments are never a conflict.
const pad = n => String(n).padStart(2, '0');
export const dateKey = (time = new Date()) => [time.getFullYear(), pad(time.getMonth() + 1), pad(time.getDate())].join('-');
export const shift = (date, days) => new Date(Date.parse(date) + days * 86400000).toISOString().slice(0, 10);
export const validDate = d => typeof d === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(d)
  && Number.isFinite(Date.parse(d)) && shift(d, 0) === d;
export const clock = n => pad(Math.floor(n / 60)) + ':' + pad(n % 60);
export function minutes(time) {
  if (!/^(?:[01]\d|2[0-3]):[0-5]\d$/.test(time)) throw Error('时间应为 00:00 到 23:59。');
  return Number(time.slice(0, 2)) * 60 + Number(time.slice(3));
}
export const duration = n => n < 60 ? n + ' 分钟' :
  Math.floor(n / 60) + ' 小时' + (n % 60 ? ' ' + n % 60 + ' 分钟' : '');
export const priorityLabel = ['', '可延后', '普通', '重要'];

export function defaultHours() {
  return { start: 540, end: 1080, lunch: true, lunchStart: 720, lunchEnd: 780 };
}

export function validateHours(h) {
  if (!h || typeof h.lunch !== 'boolean' || ![h.start, h.end, h.lunchStart, h.lunchEnd]
      .every(x => Number.isInteger(x) && x >= 0 && x <= 1439) || h.end <= h.start) {
    throw Error('请设置有效的工作起止时间。');
  }
  if (h.lunch && (h.lunchStart >= h.lunchEnd || h.lunchStart < h.start || h.lunchEnd > h.end)) {
    throw Error('午休应在工作时间内，且结束晚于开始。');
  }
}

export function validateTask(task) {
  if (!task?.title?.trim() || task.title.length > 200) throw Error('请填写 1–200 字的任务名。');
  if (!validDate(task.date)) throw Error('请选择任务可开始的日期。');
  if (!Number.isInteger(task.duration) || task.duration < 1 || task.duration > 720) throw Error('时长应为 1–720 分钟。');
  if (![1, 2, 3].includes(task.priority)) throw Error('请选择任务优先级。');
  if (task.due) {
    if (!validDate(task.due.slice(0, 10)) || task.due[10] !== 'T') throw Error('请检查截止时间。');
    minutes(task.due.slice(11));
  }
  if (task.done && !validDate(task.done)) throw Error('请检查完成日期。');
  for (const start of [task.pin, task.slot]) {
    if (start != null && (!Number.isInteger(start) || start < 0 || start + task.duration > 1440))
      throw Error('锁定时段超出当天。');
  }
}

export function validateMeeting(m) {
  if (!m?.title?.trim() || m.title.length > 200) throw Error('请填写 1–200 字的会议名。');
  if (!validDate(m.date) || !Number.isInteger(m.start) || !Number.isInteger(m.end) ||
      m.start < 0 || m.end > 1439 || m.start >= m.end) throw Error('会议应在同一天，结束晚于开始。');
}

export function freeSpans(busy, start, end) {
  const result = [];
  let cursor = start;
  for (const item of [...busy].sort((a, b) => a.start - b.start)) {
    if (item.end <= cursor || item.start >= end) continue;
    if (cursor < item.start) result.push({ start: cursor, end: item.start });
    cursor = Math.max(item.end, cursor);
  }
  if (cursor < end) result.push({ start: cursor, end });
  return result;
}

export function cutoff(task, date) {
  if (!task.due || task.due.slice(0, 10) > date) return 1440;
  if (task.due.slice(0, 10) < date) return 0;
  return minutes(task.due.slice(11));
}

function entry(task, start, type = 'flex') {
  return { type, id: task.id, title: task.title, start, end: start + task.duration, task };
}

function earliestFinish(spans, after, length, latest) {
  for (const span of spans) {
    const end = Math.max(span.start, after) + length;
    if (end > latest) return Infinity;
    if (end <= span.end) return end;
  }
  return Infinity;
}

// For a fixed subset, the earliest attainable finish dominates all later
// finishes: it admits every feasible continuation of every other ordering.
// Back-pointers recover an actual schedule rather than merely a score.
export function pack(candidates, spans) {
  const n = candidates.length;
  if (n > 14) throw Error('单批最多 14 个候选任务。');
  const size = 1 << n;
  const finish = new Float64Array(size).fill(Infinity);
  const scores = new Uint16Array(size), counts = new Uint8Array(size);
  const last = new Uint8Array(size);
  finish[0] = 0;
  let best = 0;
  for (let mask = 0; mask < size; mask++) {
    if (!Number.isFinite(finish[mask])) continue;
    if (scores[mask] > scores[best] || (scores[mask] === scores[best] &&
        (counts[mask] > counts[best] || (counts[mask] === counts[best] && finish[mask] < finish[best])))) {
      best = mask;
    }
    let remaining = (size - 1) ^ mask;
    while (remaining) {
      const bit = remaining & -remaining;
      remaining ^= bit;
      const i = 31 - Math.clz32(bit);
      const { task, weight, latest } = candidates[i];
      const next = mask | bit;
      const end = earliestFinish(spans, finish[mask], task.duration, latest);
      if (end < finish[next]) {
        finish[next] = end;
        last[next] = i;
        scores[next] = scores[mask] + weight;
        counts[next] = counts[mask] + 1;
      }
    }
  }
  const entries = [];
  for (let mask = best; mask; mask ^= 1 << last[mask]) {
    const task = candidates[last[mask]].task;
    entries.push(entry(task, finish[mask] - task.duration));
  }
  return { entries: entries.reverse(), score: scores[best] };
}

export function planDay(state, date, from = 0) {
  if (!validDate(date) || !Number.isInteger(from) || from < 0 || from > 1440) throw Error('日期或起点无效。');
  const h = state.hours;
  validateHours(h);
  const fixed = state.meetings.filter(m => m.date === date).map(m => ({ ...m, type: 'meeting' }));
  if (h.lunch) fixed.push({ id: 'lunch', type: 'pause', title: '午休', start: h.lunchStart, end: h.lunchEnd });
  const candidates = [], completed = [], problems = [];
  for (const task of state.tasks) {
    if (task.done) {
      if (task.done === date) {
        completed.push(task);
        if (task.slot != null) fixed.push(entry(task, task.slot, 'done'));
      }
      continue;
    }
    if (task.date > date) continue;
    const latest = cutoff(task, date);
    if (task.date === date && task.pin != null) {
      const item = entry(task, task.pin, 'pinned');
      fixed.push(item);
      if (item.start < h.start || item.end > h.end) problems.push(item.title + ' 不在工作时段内');
      if (item.end > latest) problems.push(item.title + ' 锁定时段晚于截止时间');
    } else {
      const weight = [0, 1, 4, 9][task.priority] * (task.due?.slice(0, 10) === date ? 2 : 1);
      candidates.push({ task, latest, weight });
    }
  }
  fixed.sort((a, b) => a.start - b.start);
  for (let i = 0; i < fixed.length; i++) {
    for (let j = i + 1; j < fixed.length && fixed[j].start < fixed[i].end; j++) {
      problems.push(fixed[i].title + ' 与 ' + fixed[j].title + ' 在 ' + clock(fixed[j].start) + ' 冲突');
    }
  }
  const start = Math.max(h.start, from);
  const open = freeSpans(fixed, start, h.end);
  const backlog = [], eligible = [];
  for (const c of candidates) {
    const { task, latest } = c;
    const longest = Math.max(0, ...open.map(s => Math.min(s.end, latest) - s.start));
    if (latest <= start) backlog.push({ task, reason: '截止时间已过，需延后或改期' });
    else if (longest < task.duration) backlog.push({ task,
      reason: `需连续 ${task.duration} 分钟，可用最长 ${longest} 分钟` });
    else eligible.push(c);
  }
  eligible.sort((a, b) => b.weight - a.weight || a.latest - b.latest || a.task.date.localeCompare(b.task.date));
  const entries = [...fixed];
  let free = open, score = 0;
  for (let i = 0; i < eligible.length; i += 14) {
    const group = eligible.slice(i, i + 14);
    const solution = pack(group, free);
    entries.push(...solution.entries);
    score += solution.score;
    free = freeSpans(entries, start, h.end);
    const chosen = new Set(solution.entries.map(t => t.id));
    for (const { task } of group) {
      if (!chosen.has(task.id)) backlog.push({ task, reason: '有限时段已优先分给其他任务' });
    }
  }
  entries.sort((a, b) => a.start - b.start);
  const sum = spans => spans.reduce((a, s) => a + s.end - s.start, 0);
  const scheduled = entries.filter(e => e.task && !e.task.done);
  return { date, entries, free, problems, backlog, score, completed, scheduled,
    exact: eligible.length <= 14, focusMinutes: sum(scheduled), freeMinutes: sum(free),
    doneMinutes: completed.reduce((n, t) => n + t.duration, 0) };
}
