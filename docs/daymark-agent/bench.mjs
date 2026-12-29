// Generated data only. This compares scheduling decisions, not model ratings.
import { performance } from 'node:perf_hooks';
import assert from 'node:assert/strict';
import { pack } from './schedule.mjs';
import { Library } from './library.mjs';
import { example } from './workspace.mjs';

// A greedy baseline commits the highest-weight remaining task to its earliest slot.
function greedy(tasks, windows) {
  const order = [...tasks].sort((a, b) => b.weight - a.weight || a.latest - b.latest);
  const spans = structuredClone(windows);
  let total = 0;
  for (const item of order) {
    const slot = spans.find(w => w.start + item.task.duration <= Math.min(w.end, item.latest));
    if (!slot) continue;
    slot.start += item.task.duration;
    total += item.weight;
  }
  return total;
}

let seed = 713;
function random(limit) {
  seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
  return Math.floor(seed / 2 ** 32 * limit);
}
function make(count) {
  return Array.from({ length: count }, (_, i) => ({
    task: { id: i, duration: (random(6) + 1) * 15 },
    latest: [660, 720, 900, 1080][random(4)],
    weight: [1, 4, 9, 2, 8, 18][random(6)],
  }));
}
const windows = [{ start: 540, end: 615 }, { start: 660, end: 720 },
  { start: 780, end: 900 }, { start: 945, end: 1080 }];
let optimal = 0, baseline = 0, wins = 0;
for (let i = 0; i < 200; i++) {
  const day = make(10);
  const a = pack(day, windows).score;
  const b = greedy(day, windows);
  assert.ok(a >= b);
  optimal += a;
  baseline += b;
  wins += Number(a > b);
}
console.log({ scenarios: 200, tasksPerDay: 10, baseline, optimal, wins, ties: 200 - wins });

const sample = example('2026-12-29');
const cases = [
  ['海报印刷需要什么格式？', 'coast', 3],
  ['出血', 'coast', 3],
  ['cmyk', 'coast', 3],
  ['访谈对象的职业', 'design', 2],
  ['录音授权', 'design', 6],
  ['摄影练习选题是什么？', 'weekly', 3],
  ['书脊', 'design', 2],
  ['留言册放在哪里？', 'coast', 10],
];
const library = new Library(sample.sources);
let textHits = 0, rankedHits = 0;
for (const [query, source, line] of cases) {
  const exact = library.lines.find(x => x.text.toLowerCase().includes(query.toLowerCase()));
  const [ranked] = library.search(query, 1);
  const correct = result => Number(result?.source === source && result.line === line);
  textHits += correct(exact);
  rankedHits += correct(ranked);
  console.log(query, ranked?.name ?? '—', ranked?.line ?? '—', correct(ranked) ? '✓' : '×');
}
console.log({ handLabeledQueries: cases.length, exactSubstringTop1: textHits, bm25Top1: rankedHits });

function duration(label, fn, runs) {
  for (let i = 0; i < 4; i++) fn();
  const values = [];
  for (let i = 0; i < runs; i++) {
    const start = performance.now();
    fn();
    values.push(performance.now() - start);
  }
  values.sort((a, b) => a - b);
  const q = p => values[Math.ceil(values.length * p) - 1].toFixed(3);
  return { label, runs, 'median ms': q(0.50), 'p95 ms': q(0.95) };
}

const notes = Array.from({ length: 100 }, (_, i) => ({
  name: '演示文件' + i, id: String(i),
  text: Array.from({ length: 24 }, (_, j) =>
    `版本 Paper-${i} 第 ${j} 项，核对印刷文件与装帧尺寸。`).join('\n'),
}));
const index = new Library(notes);
const dense = make(14).map(c => ({ ...c, latest: 1080, task: { ...c.task, duration: 15 } }));
console.log(process.version, process.platform, process.arch);
console.table([
  duration('14 tasks · all subsets feasible', () => pack(dense, windows), 50),
  duration('index · 2,400 lines', () => new Library(notes), 20),
  duration('search · 2,400 lines', () => index.search('Paper-42 印刷文件'), 100),
]);
