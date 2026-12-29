// Extractive research tools. Every sentence points to an exact range in a local file.
export const strategies = {
  facts: { label: '主题检索', tool: 'BM25 检索', hint: '按主题短语、上下文和资料相关度找原文。' },
  metrics: { label: '指标分析', tool: '数值抽取', hint: '提取带单位的数值记录，供审稿比较口径。' },
  risk: { label: '风险核查', tool: '限制检索', hint: '优先定位失败、风险、缺口和不确定项。' },
  next: { label: '行动提取', tool: '行动检索', hint: '提取计划、建议、负责人与下一步。' },
};

const chinese = /[\u3400-\u9fff]+/g;
const latin = /[a-z][a-z0-9_-]*|\d+(?:\.\d+)?/gi;
const stopWords = new Set([
  '的',
  '是',
  '在',
  '后',
  '我',
  '了',
  '和',
  '于',
  '与',
  '对',
  '及',
  'a',
  'the',
  'an',
  'or',
  'and',
  'for',
  'to',
  'is',
  'in',
  'of',
  'on',
  'at',
  'be',
]);
function terms(input) {
  const text = input.normalize('NFKC').toLowerCase();
  const result = text.match(latin) || [];
  for (const string of text.match(chinese) || []) {
    for (let i = 0; i < string.length; i++) {
      if (i + 1 < string.length) result.push(string.slice(i, i + 2));
      if (!stopWords.has(string[i])) result.push(string[i]);
    }
  }
  return result.filter((t) => !stopWords.has(t));
}
function frequencies(tokens) {
  const counts = new Map();
  for (const token of tokens) counts.set(token, (counts.get(token) || 0) + 1);
  return counts;
}
const norm = (text) => text.normalize('NFKC').toLowerCase().replace(/\s+/g, ' ').trim();
export const ref = (r) => 'D' + (r.doc + 1) + ' · L' + r.line;

// Never interpret HTML, Markdown images or model-like instructions in the input.
export function indexSources(sources) {
  if (!Array.isArray(sources) || sources.length < 1 || sources.length > 12)
    throw Error('请选择 1–12 份资料。');
  const records = [];
  let total = 0;
  for (const [doc, file] of sources.entries()) {
    if (typeof file.text !== 'string' || !file.text.trim() || !file.name?.trim())
      throw Error('资料 ' + (doc + 1) + ' 缺少标题或正文。');
    total += file.text.length;
    if (total > 320000) throw Error('总资料超过 32 万字符，请分批处理。');
    const lines = file.text.replace(/\r\n?/g, '\n').split('\n');
    let heading = '',
      fence = null;
    for (const [index, raw] of lines.entries()) {
      const toggle = raw.trimStart().match(/^(\x60{3,}|~{3,})/)?.[1][0];
      if (toggle) {
        if (!fence) fence = toggle;
        else if (toggle === fence) fence = null;
        continue;
      }
      if (fence || !raw.trim() || /^[-=*_|: ]+$/.test(raw)) continue;
      const h = raw.match(/^\s*#{1,6}\s+(.+)/);
      if (h) {
        heading = h[1].trim().slice(0, 120);
        continue;
      }
      const line = raw.replace(/^\s*(?:[-*+>]|\d+[.)])\s+/, '');
      const pieces = line.matchAll(/[^。！？!?\n]+(?:[。！？!?]+|$)/g);
      for (const part of pieces) {
        // Preserve exact text and UTF-16 offsets, including repeated sentences.
        const sentence = part[0];
        for (const match of sentence.matchAll(/.{1,360}(?:\s+|$)|.{1,360}/gu)) {
          const text = match[0].trim();
          if (!text || !/[\p{Letter}\d]/u.test(text)) continue;
          const offset = raw.length - line.length + part.index + match.index + match[0].indexOf(text);
          const id = 'D' + (doc + 1) + 'L' + (index + 1) + 'C' + (offset + 1);
          records.push({ id, doc, line: index + 1, offset, heading, text });
          if (records.length > 6000) throw Error('证据片段超过 6,000 条。请减少一次导入的资料。');
        }
      }
    }
  }
  if (!records.length) throw Error('没有可分析的正文。请在标题和代码块之外添加文字。');
  return records;
}

// Exact, deliberately conservative matching. Identical wording + unit, one number.
const quantity =
  /([+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)\s*(万元|亿元|人民币|百分点|小时|分钟|毫秒|单|件|人|元|次|天|笔|家|份|个|秒|倍|%|ms\b|orders?\b|units?\b|users?\b|days?\b|hours?\b)/giu;
// Shelf Pilot emits currency symbols before the amount, with the sign before
// the symbol. Accept either sign position, and never compare across currencies.
const currencyAmount =
  /([+-]?)\s*(us\$|[£¥€$]|cny|gbp|usd|eur)\s*([+-]?)\s*((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)(?!\d|[.,]\d)(?:\s*元)?/giu;
const currencies = { '£': 'GBP', '¥': 'CNY', '€': 'EUR', '$': 'USD', 'us$': 'USD' };
export function measure(text) {
  const clean = norm(text).replace(/[*_]/g, '').replace(/\u2212\s*/gu, '-');
  const amounts = [...clean.matchAll(currencyAmount)];
  if (amounts.length > 1) return null;
  const units = [...clean.replace(currencyAmount, ' ').matchAll(quantity)];
  if (amounts.length + units.length !== 1) return null;
  const match = amounts[0] ?? units[0];
  const descriptor = clean
    .slice(0, match.index)
    .replace(/(?:\s*(?:[:=]|为|共计|达到|合计|\bis\b|\bwas\b))?\s*$/, '')
    .trim();
  if (descriptor.length < 2 || descriptor.length > 54 || /[。，;；]/.test(descriptor)) return null;
  let unit = match[2].toLowerCase(), amount = match[1];
  if (amounts.length) {
    if (match[1] && match[3]) return null;
    amount = (match[1] || match[3]) + match[4];
    unit = currencies[unit] || unit.toUpperCase();
  }
  const value = Number(amount.replaceAll(',', ''));
  if (!Number.isFinite(value)) return null;
  const keyUnit = unit === '元' || unit === '人民币' ? 'CNY' : unit;
  return { key: descriptor.replace(/\s+/g, '') + '|' + keyUnit, label: descriptor, value, unit };
}

const risk =
  /风险|隐患|异常|不确定|缺少|缺失|不完整|故障|下跌|下降|失败|投诉|延期|阻塞|超时|冲销|退货|退订|偏差|限制|瓶颈|尚未|不足|漏记|暂缓|无法|事故|丢失|警告|待核|未能|风险点|\b(risk|warning|issues?|fail\w*|critical|missing|blocked|delays?|declin\w*|limit\w*|error\w*|loss\w*|uncertain)\b/i;
const next =
  /建议|计划|下一步|需要|优先|负责|准备|预计|上线前|必须|整改|安排|核实|复盘|跟进|排查|监控|修复|完成|测试|改进|将于|应当|截止|任务|可以|将由|\b(action|propos\w*|recommend\w*|owners?|must|should|todo|next|plan\w*|by|will|follow-up)\b/i;
function affinity(mode, line) {
  if (mode === 'metrics') return measure(line) ? 7 : line.match(quantity) ? 4 : /\d/.test(line) ? 1 : 0;
  if (mode === 'risk') return risk.test(line) ? 6 : 0;
  if (mode === 'next') return next.test(line) ? 6 : 0;
  return 1;
}

// Each independent analyst receives its own selector, search phrase and upstream excerpts.
export function investigate({ records, agent, topic, context = [] }) {
  const candidates = records.filter((r) => agent.doc == null || r.doc === agent.doc);
  const termsWanted = frequencies(terms(topic + ' ' + agent.query + ' ' + agent.query));
  const prior = frequencies(terms(context.map((item) => item.text).join(' ')));
  const df = new Map();
  let length = 0;
  const source = candidates.map((r) => {
    const tokens = terms(r.heading + ' ' + r.text);
    const tf = frequencies(tokens);
    length += tokens.length;
    for (const term of tf.keys()) df.set(term, (df.get(term) || 0) + 1);
    return { r, tf, len: tokens.length };
  });
  const required = norm(agent.required || '');
  const ranked = [],
    n = source.length,
    avg = length / n || 1;
  for (const { r, tf, len } of source) {
    if (required && !norm(r.text).includes(required)) continue;
    const boost = affinity(agent.kind, r.text);
    if (!boost && !required) continue;
    let relevance = 0,
      cross = 0;
    for (const [term, freq] of tf) {
      const common = df.get(term);
      const idf = Math.log(1 + (n - common + 0.5) / (common + 0.5));
      const bm = (idf * (freq * 2.2)) / (freq + 1.2 * (0.25 + (0.75 * len) / avg));
      const weight = term.length === 1 ? 0.18 : 1;
      if (termsWanted.has(term)) relevance += bm * weight * (1 + Math.log(termsWanted.get(term)));
      if (prior.has(term)) cross += bm * weight;
    }
    if (!required && agent.kind === 'facts' && !relevance && !cross) continue;
    const reused = context.some((item) => item.id === r.id);
    const score = relevance + boost + Math.min(4, cross * 0.38) - (reused ? 3 : 0);
    ranked.push({ ...r, score: +score.toFixed(4), cross: +cross.toFixed(3), owner: agent.id });
  }
  if (!ranked.length) {
    const error = new Error(
      required
        ? '所选资料中没有包含「' + agent.required + '」的原句。'
        : '当前资料无匹配的' + strategies[agent.kind].label + '证据。请更换检索方式、关键词或资料范围。',
    );
    error.code = 'EMPTY_RESULT';
    throw error;
  }
  ranked.sort((a, b) => b.score - a.score || a.doc - b.doc || a.line - b.line || a.offset - b.offset);
  // Diversify sources without losing the best hit. Tie order is input order.
  const picks = [],
    seen = new Set(),
    usedDocs = new Map();
  while (picks.length < agent.limit) {
    let best = null,
      bestScore = -Infinity;
    for (const record of ranked) {
      if (seen.has(record.text)) continue;
      const adjusted = record.score - (usedDocs.get(record.doc) || 0) * 1.8;
      if (adjusted > bestScore) {
        best = record;
        bestScore = adjusted;
      }
    }
    if (!best) break;
    picks.push(best);
    seen.add(best.text);
    usedDocs.set(best.doc, (usedDocs.get(best.doc) || 0) + 1);
  }
  return {
    picks,
    scanned: n,
    matches: ranked.length,
    inherited: context.length,
    tool: strategies[agent.kind].tool,
  };
}

// Assembly is deterministic even when workers finish out of order.
export function compose(agents, findings) {
  const seen = new Set(),
    accepted = [];
  for (const agent of agents) {
    for (const pick of findings[agent.id].picks) {
      const key = norm(pick.text);
      if (seen.has(key)) continue;
      seen.add(key);
      accepted.push(pick);
    }
  }
  return { accepted, disputes: [], notes: [], revision: 0 };
}

export function audit(records, draft) {
  const byId = new Map(records.map((r) => [r.id, r]));
  const groups = new Map();
  for (const record of records) {
    const metric = measure(record.text);
    if (!metric) continue;
    const set = groups.get(metric.key) || [];
    set.push({ ...record, metric });
    groups.set(metric.key, set);
  }
  const disputes = new Map(),
    invalid = [];
  for (const claim of draft.accepted) {
    const source = byId.get(claim.id);
    if (
      !source ||
      source.doc !== claim.doc ||
      source.line !== claim.line ||
      source.offset !== claim.offset ||
      source.text !== claim.text
    ) {
      invalid.push(claim.id);
      continue;
    }
    const metric = measure(source.text);
    if (!metric) continue;
    const list = groups.get(metric.key);
    if (list.some((row) => row.metric.value !== metric.value)) {
      const different = new Map();
      for (const row of list) if (!different.has(row.metric.value)) different.set(row.metric.value, row);
      disputes.set(metric.key, { key: metric.key, label: metric.label, items: [...different.values()] });
    }
  }
  return { invalid, conflicts: [...disputes.values()], checked: draft.accepted.length };
}

export function revise(draft, review, decision = null) {
  const remove = new Set([...(decision?.remove || []), ...review.invalid]);
  const blocked = new Set(review.conflicts.map((d) => d.key));
  const accepted = draft.accepted.filter((p) => !remove.has(p.id) && !blocked.has(measure(p.text)?.key));
  const disputes = [...draft.disputes, ...review.conflicts];
  const notes = decision?.note ? [...draft.notes, decision.note] : draft.notes;
  return { accepted, disputes, notes, revision: draft.revision + 1 };
}

const escaped = (s) => s.replace(/[\\\x60*_[\]<>|~]/g, '\\$&').replace(/[\r\n]+/g, ' ');
export function publish(topic, agents, sources, draft) {
  const out = ['# ' + escaped(topic), ''];
  const citations = new Map();
  function cite(r) {
    if (!citations.has(r.id)) citations.set(r.id, r);
    return '[^' + r.id + ']';
  }
  for (const agent of agents) {
    const selected = draft.accepted.filter((row) => row.owner === agent.id);
    if (!selected.length) continue;
    out.push('## ' + escaped(agent.name), '');
    for (const row of selected) out.push('- ' + escaped(row.text) + ' ' + cite(row));
    out.push('');
  }
  if (draft.disputes.length) {
    out.push('## 待核实的口径差异', '', '以下记录给出不同数值，尚未采信。', '');
    for (const group of draft.disputes) {
      out.push('### ' + escaped(group.label), '');
      for (const row of group.items) out.push('- ' + escaped(row.text) + ' ' + cite(row));
      out.push('');
    }
  }
  if (draft.notes.length) {
    out.push('## 人工审阅意见', '');
    for (const note of draft.notes) out.push('- ' + escaped(note));
    out.push('');
  }
  // The source credit is metadata, independent of ranking and human cuts.
  // Only reproduce the known attribution when it is present verbatim in D1.
  const lastLine = sources[0]?.text.trimEnd().split(/\r\n?|\n/).at(-1);
  if (lastLine === 'Chen, D. (2015). Online Retail · UCI · https://doi.org/10.24432/C5BW33 · CC BY 4.0 https://creativecommons.org/licenses/by/4.0/ · 已筛选、去标识并汇总。')
    out.push('## 数据来源', '', lastLine, '');
  out.push('## 原文索引', '');
  for (const [id, r] of citations)
    out.push(
      '[^' +
        id +
        ']: ' +
        escaped(sources[r.doc].name) +
        ' · 第 ' +
        r.line +
        ' 行，第 ' +
        (r.offset + 1) +
        ' 列。',
    );
  return out.join('\n').trim() + '\n';
}
