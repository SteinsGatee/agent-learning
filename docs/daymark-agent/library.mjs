import { Session, readJournal } from './nanobot.mjs';
import { clock, minutes, shift, validDate } from './schedule.mjs';

export const newId = () => crypto.randomUUID();

export function decodeSource(name, body) {
  if (typeof body !== 'string' || body.length > 180_000) throw Error('单份资料最多 18 万字。');
  const raw = body.replace(/^\uFEFF/, '').replace(/\r\n?/g, '\n');
  let kind = '笔记', text = raw, ignored = 0;
  if (/\.jsonl$/i.test(name)) {
    const journal = readJournal(raw);
    ignored = journal.ignored.length;
    kind = 'nanobot 记忆';
    text = journal.entries.map(r => `## ${r.timestamp} · 游标 ${r.cursor} · 原始行 ${r.line}\n${r.content}`).join('\n\n');
  } else if (/\.json$/i.test(name)) {
    let payload;
    try { payload = JSON.parse(raw); } catch { throw Error('请选择有效的 JSON 文件。'); }
    if (!Array.isArray(payload?.messages)) throw Error('这里读取 nanobot 会话。恢复工作区请用「备份与恢复」。');
    const messages = new Session(payload).history();
    ignored = payload.messages.length - messages.length;
    kind = 'nanobot 会话';
    text = messages.map(m => '## ' + (m.role === 'user' ? '用户' : '助手') +
      (m.timestamp ? ' · ' + m.timestamp : '') + '\n' + m.content).join('\n\n');
  } else if (!/\.(md|txt|markdown)$/i.test(name)) {
    throw Error('支持 Markdown、TXT、nanobot 会话 JSON 和记忆 JSONL。');
  }
  if (!text.trim()) throw Error('没有可以读取的正文。请检查资料格式。');
  return { id: newId(), name, text, kind, ignored };
}

function normalize(text) {
  return text.normalize('NFKC').toLowerCase();
}

// A bigram can distinguish 预算 from 结算; unigrams keep single-character
// queries usable. ASCII product names and versions are preserved as tokens.
function terms(text) {
  const tokens = [];
  for (const part of normalize(text).match(/\p{Script=Han}+|[a-z0-9]+(?:[._-][a-z0-9]+)*/gu) ?? []) {
    if (/^[a-z0-9]/.test(part)) tokens.push(part);
    else {
      const chars = Array.from(part);
      for (let i = 0; i < chars.length; i++) {
        tokens.push(chars[i]);
        if (i) tokens.push(chars[i - 1] + chars[i]);
      }
    }
  }
  return tokens;
}

export class Library {
  constructor(sources) {
    this.lines = [];
    this.index = new Map();
    let total = 0;
    for (const source of sources) {
      let heading = '';
      for (const [i, text] of source.text.split('\n').entries()) {
        if (!text.trim()) continue;
        const section = text.match(/^[#]{1,6}\s+(.+)/);
        if (section) heading = section[1];
        const tokens = terms(text);
        const n = this.lines.length;
        this.lines.push({ source: source.id, name: source.name, line: i + 1, heading,
          text, length: tokens.length });
        total += tokens.length;
        const frequencies = new Map();
        for (const term of tokens) frequencies.set(term, (frequencies.get(term) ?? 0) + 1);
        for (const [term, count] of frequencies) {
          if (!this.index.has(term)) this.index.set(term, []);
          this.index.get(term).push([n, count]);
        }
      }
    }
    this.average = total / this.lines.length || 1;
  }

  search(query, limit = 5, source = null) {
    const phrase = normalize(query.trim());
    const words = new Set(terms(phrase));
    const scores = new Map();
    const k = 1.2, b = 0.75;
    for (const word of words) {
      const postings = this.index.get(word);
      if (!postings) continue;
      const idf = Math.log(1 + (this.lines.length - postings.length + 0.5) / (postings.length + 0.5));
      const weight = /^\p{Script=Han}$/u.test(word) && words.size > 1 ? 0.14 : 1;
      for (const [n, count] of postings) {
        const line = this.lines[n];
        if (source && line.source !== source) continue;
        const norm = 1 - b + b * line.length / this.average;
        const tf = (k + 1) * count / (count + k * norm);
        scores.set(n, (scores.get(n) ?? 0) + idf * tf * weight);
      }
    }
    const hits = [];
    for (const [n, score] of scores) {
      const line = this.lines[n];
      const hit = normalize(line.text);
      const exact = hit.includes(phrase);
      // Don't present a single shared character as evidence for a phrase.
      if (!exact && words.size > 1 && ![...words].some(token => token.length > 1 && hit.includes(token))) continue;
      const checklist = /^\s*(?:[-*+]\s*\[|todo\b)/.test(hit);
      const penalty = checklist && !/任务|待办|todo/.test(phrase) ? 0.72 : 1;
      hits.push({ ...line, score: score * penalty + (exact ? 2 : 0) });
    }
    return hits.sort((a, b) => b.score - a.score).slice(0, limit);
  }
}

// Normalize numbers only inside dates, times and durations. Leave task titles,
// invoice codes and weekday names alone.
function temporalText(raw) {
  const digit = {零:0,〇:0,一:1,二:2,两:2,三:3,四:4,五:5,六:6,七:7,八:8,九:9};
  return raw.replace(/(?<!周|星期)[零〇一二两三四五六七八九十]{1,4}(?=年|月|日|号|点|分(?!析|之)|(?:个)?半?小时)/g, (word, index) => {
    // An unqualified phrase such as “一点建议” is not a clock.
    const suffix = raw.slice(index + word.length);
    if (/^点(?!钟|半|前|至|到|[\d零〇一二三四五六七八九十\s~～—–-]|$)/.test(suffix) &&
        !/(?:上午|下午|晚上|早上|中午|凌晨|明早|明晚)\s*$/.test(raw.slice(0,index))) return word;
    if (!word.includes('十')) return Array.from(word, c=>digit[c]).join('');
    const [tens,ones]=word.split('十');
    return String((digit[tens] ?? 1) * 10 + (digit[ones] ?? 0));
  });
}

const calendarDate = /(?<!\d)(?:(\d{4})[-/](\d{1,2})[-/](\d{1,2})(?!\d)|(?:(\d{4})\s*年\s*)?(\d{1,2})\s*月\s*(\d{1,2})\s*[日号])/;
const weekday = /(下|本|这)?(?:周|星期)([一二三四五六日天])/;
function resolveDate(text, anchor) {
  const m = text.match(calendarDate);
  if (m) {
    const year = m[1] || m[4];
    const suffix = '-' + (m[2] || m[5]).padStart(2,'0') + '-' + (m[3] || m[6]).padStart(2,'0');
    // Without a year use the next occurrence, including today.
    let value = (year || anchor.slice(0,4)) + suffix;
    if (!year && value < anchor) value = (Number(anchor.slice(0,4)) + 1) + suffix;
    if (!validDate(value)) throw Error('日期无效，请检查 ' + m[0]);
    return value;
  }
  if (/后天/.test(text)) return shift(anchor, 2);
  if (/明天|明早|明晚/.test(text)) return shift(anchor, 1);
  const week = text.match(weekday);
  if (week) {
    const current = (new Date(anchor).getUTCDay() + 6) % 7;
    const target = '一二三四五六日'.indexOf(week[2].replace('天', '日'));
    const next = week[1] === '下' || (!week[1] && target < current);
    return shift(anchor, target - current + (next ? 7 : 0));
  }
  return anchor;
}

export const workDate = (raw, anchor) => resolveDate(temporalText(raw), anchor);

const timeTerms = /(?<!\d)(?:(上午|下午|晚上|早上|中午|凌晨|明早|明晚)\s*)?(\d{1,2})\s*(?:[:：]\s*(\d{2})(?!\d)|点(?:钟|\s*(半)|\s*(\d{1,2})\s*分(?!钟))?)/;
function asMinutes(match, inherited) {
  const part = match[1] || inherited;
  let hours = Number(match[2]);
  if ((['下午','晚上','明晚'].includes(part) && hours < 12) || (part === '中午' && hours < 6)) hours += 12;
  if (part === '凌晨' && hours === 12) hours = 0;
  const mins = match[3] || match[5] || (match[4] ? '30' : '00');
  return minutes(String(hours).padStart(2, '0') + ':' + mins.padStart(2,'0'));
}

// Consume the clock first, so 10点15分 cannot become a 15-minute task.
function timing(text) {
  const first = text.match(timeTerms);
  if (!first) return { rest:text, start:null };
  const start = asMinutes(first);
  const before = text.slice(0, first.index);
  const after = text.slice(first.index + first[0].length);
  const separator = after.match(/^\s*[-—–至到~～]\s*/);
  if (separator) {
    const second = after.slice(separator[0].length).match(timeTerms);
    if (second?.index === 0) {
      const end = asMinutes(second, first[1]);
      if (end <= start) throw Error('同一天的结束时间应晚于开始时间，请核对上午和下午');
      return { start, end, rest:before+' '+after.slice(separator[0].length+second[0].length) };
    }
  }
  const deadline = /^\s*(?:之前|前)/.test(after);
  return { start, deadline, rest:before+' '+after.replace(/^\s*(?:之前|前)/,'') };
}

export function durationIn(raw) {
  const text=temporalText(raw);
  const length=text.match(/(?:(\d+(?:\.\d+)?)\s*(?:个?小时|hours?|h)\s*(?:(\d+)\s*(?:分钟|分|mins?|m)|半)?|(\d+)\s*个半小时|半个?小时|(\d+)\s*(?:分钟|分|mins?|m))(?![a-z])/i);
  if (!length) return {rest:text};
  const value = length[1] ? Number(length[1])*60 + Number(length[2] || 0) + (length[0].endsWith('半') ? 30 : 0)
    : length[3] ? Number(length[3])*60+30 : length[4] ? Number(length[4]) : 30;
  return { duration:Math.round(value), rest:text.replace(length[0],' ') };
}

// Imported checkboxes and explicit TODO markers only produce editable proposals.
export function parseDraft(raw, anchor, origin = null) {
  const text = temporalText(raw.replace(/^\s*(?:[-*+]\s*\[\s*\]|(?:TODO|待办|任务)\s*[:：])/i, '').trim());
  const date = resolveDate(text, anchor);
  const time = timing(text.replace(calendarDate,' ').replace(/(^|\s)T(?=\d{1,2}[:：])/, '$1').replace(weekday,' '));
  const {duration=30,rest} = durationIn(time.rest);
  const priority = /重要|紧急|高优|!高|P0|P1\b/i.test(text) ? 3 : /可延后|低优|P3\b/i.test(text) ? 1 : 2;
  let title = rest.replace(/今天|明天|明早|明晚|后天/g, ' ').replace(/!高|#重要|#紧急|#可延后|#低优|\bP[0-3]\b/gi, ' ')
    .replace(/截止(?:到)?|最晚|预计(?:用时)?|耗时|用时|优先级/g, ' ');
  title = title.replace(/[（(\[]\s*[）)\]]/g, '').replace(/^[\s·,，|:：\-]+|[\s·,，|:：\-。]+$/g, '').replace(/\s+/g, ' ');
  const common = { id: newId(), title: title || '未命名任务', date, origin };
  if (time.end != null) return { ...common, type: 'meeting', start:time.start, end:time.end };
  const deadline = /截止|最晚/.test(text) || time.deadline;
  const due = deadline ? date + 'T' + (time.start == null ? '23:59' : clock(time.start)) : '';
  return { ...common, type: 'task', date: deadline && date > anchor ? anchor : date,
    due, duration, priority, pin: deadline ? null : time.start, done: null, slot: null };
}

// Shelf Pilot exports a structured checklist. Only the leading date and final
// priority tag are controls. Product codes such as 46000M and P1 are literal.
function shelfTask(text, anchor, origin) {
  const body = text.replace(/^\s*-\s*\[\s*\]\s*/, '').trim();
  const date = body.match(/^(\d{4}-\d{2}-\d{2})(?:\s+|$)/);
  if (date && !validDate(date[1])) throw Error('日期无效，请检查 ' + date[1]);
  const label = body.slice(date?.[0].length ?? 0);
  const tag = label.match(/\s+#(重要|可延后)$/);
  const name = label.slice(0, tag?.index).replace(/\\([<>|*_\x60\[\]\\])/g, '$1').trim();
  if (!name) throw Error('缺少复核事项名称');
  // The editor counts UTF-16 units. Keep the full source at origin and avoid
  // splitting a surrogate pair immediately before the ellipsis.
  const title = name.length <= 200 ? name : name.slice(0,199).replace(/[\uD800-\uDBFF]$/, '').trimEnd() + '…';
  return { type:'task', id:newId(), title, date:date?.[1] ?? anchor, origin,
    priority:tag ? (tag[1] === '重要' ? 3 : 1) : 2, duration:30, due:'', pin:null, done:null, slot:null };
}

export function extract(sources, date) {
  const proposals = [];
  for (const doc of sources) {
    let fence = null;
    const lines = doc.text.split('\n');
    const handoff = lines.find(line=>line.trim())?.trim() === '# Shelf Pilot · 经营复核';
    for (const [i, text] of lines.entries()) {
      const marker = text.trimStart().match(/^(\x60{3,}|~{3,})/)?.[1];
      if (marker && (!fence || marker[0] === fence[0])) { fence = fence ? null : marker; continue; }
      if (fence || !/^\s*(?:[-*+]\s*\[\s*\]|(?:TODO|待办|任务)\s*[:：])/i.test(text)) continue;
      const origin = { source: doc.id, line: i + 1 };
      const parse = handoff && /^\s*-\s*\[\s*\]/.test(text) ? shelfTask : parseDraft;
      try { proposals.push(parse(text, date, origin)); }
      catch (error) {
        proposals.push({ ...parseDraft('请核对日期', date, origin), title: text.slice(0, 200), warning: error.message });
      }
    }
  }
  return proposals;
}
