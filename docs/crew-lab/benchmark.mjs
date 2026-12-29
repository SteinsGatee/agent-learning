import assert from 'node:assert/strict';
import { performance } from 'node:perf_hooks';
import { Annotation, StateGraph, START, END, MemorySaver } from '@langchain/langgraph';
import { Newsroom } from './crew.mjs';
import { storefront } from './examples.mjs';

// Standalone upstream comparison: identical wave of three tasks, one join.
// This intentionally does not use any Crew Lab scheduling or retrieval code.
async function probe(maxConcurrency) {
  const visits = Annotation.Root({ done: Annotation({ reducer: (a, b) => a.concat(b), default: () => [] }) });
  const graph = new StateGraph(visits);
  const names = ['a1', 'a2', 'a3'];
  for (const name of names) graph.addNode(name, async () => ({ done: [name] })).addEdge(START, name);
  graph
    .addNode('joined', () => ({ done: ['joined'] }))
    .addEdge(names, 'joined')
    .addEdge('joined', END);
  const app = graph.compile({ checkpointer: new MemorySaver() });
  const config = { configurable: { thread_id: 'comparison' }, maxConcurrency };
  await app.invoke({ done: [] }, config);
  const snapshot = await app.getState(config);
  return { maxConcurrency, completed: snapshot.values.done, pending: snapshot.next };
}
console.log('Upstream @langchain/langgraph 1.8.2 · three nodes + join');
for (const slots of [1, 2, 3]) console.log(await probe(slots));

const large = storefront();
large.sources = large.sources.map((source, i) => ({
  name: source.name,
  text: Array.from({ length: 450 }, (_, j) => {
    const batch = (i + 1) * 1000 + j;
    return [
      '批次 ' + batch + ' 商品发货量为 ' + (240 + j) + ' 件。',
      '批次 ' + batch + ' 的履约风险在于雨天延期与投诉。',
      '批次 ' + batch + ' 由物流组负责核对未发件并完成交接。',
    ].join('\n');
  }).join('\n'),
}));

console.log('Crew Lab · 4,050 original source sentences · warmup + 5 runs per setting');
const series = { 1: [], 3: [] };
let baseline;
for (let pass = 0; pass <= 5; pass++) {
  for (const concurrency of pass % 2 ? [3, 1] : [1, 3]) {
    const start = performance.now();
    const session = await new Newsroom({ ...large, concurrency }).start();
    const ms = performance.now() - start;
    assert.equal(session.status, 'approval', session.message);
    assert.equal(session.values.indexed, 4050);
    if (!baseline) baseline = session.values.draft;
    else assert.deepEqual(session.values.draft, baseline);
    if (pass) series[concurrency].push(ms);
  }
}
for (const [slots, values] of Object.entries(series)) {
  const median = values.slice().sort((a, b) => a - b)[2];
  console.log(
    'workers=' + slots,
    'times(ms)=' + values.map((v) => v.toFixed(1)).join(', '),
    'median(ms)=' + median.toFixed(1),
  );
}
console.log('All drafts matched. Node', process.version, process.platform, process.arch);
