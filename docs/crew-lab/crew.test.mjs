import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Newsroom, layersOf, replay, validate } from './crew.mjs';
import { investigate, audit, indexSources, measure, compose } from './research.mjs';
import { storefront, playtest } from './examples.mjs';

const local = { execute: async (task) => investigate(task) };
const run = async (plan = storefront(), options = local) => new Newsroom(plan, options).start();
function peak(trace) {
  let running = 0,
    max = 0;
  for (const e of trace)
    if (/^a\d/.test(e.id)) {
      if (e.status === 'running') running++;
      else running--;
      max = Math.max(max, running);
    }
  return max;
}

test('precise provenance survives CRLF, headings, code fences, repeats and Unicode', () => {
  const sources = [
    {
      name: '核验.md',
      text: [
        '# 出口',
        '- 首批入库。首批入库。',
        '~~~',
        '暂不引用',
        '~~~',
        '备货 20 件。',
        '帆'.repeat(420),
      ].join('\r\n'),
    },
  ];
  const rows = indexSources(sources);
  assert.equal(rows.length, 5);
  assert.equal(new Set(rows.map((r) => r.id)).size, 5);
  for (const row of rows) {
    const line = sources[0].text.split('\r\n')[row.line - 1];
    assert.equal(line.slice(row.offset, row.offset + row.text.length), row.text);
    assert.equal(row.heading, '出口');
    assert.ok(row.text.length <= 360);
  }
  assert.throws(() => indexSources([{ name: '标题', text: '# 没有正文' }]));
});

test('currency and quantity keys require compatible titles and units', () => {
  assert.equal(measure('首周订单为 1,200 单。').value, 1200);
  assert.equal(measure('首周订单为 1,200 单。').key, measure('首周订单：1200 单').key);
  assert.notEqual(measure('首周订单为 1200 单').key, measure('首周订单为 1200 件').key);
  assert.equal(measure('发出 10 件，退回 3 件'), null);
  assert.equal(measure('首周成交转化率为 3.8%。').value, 3.8);
});

test('citation audit rejects a wrong offset or a fabricated sentence', () => {
  const docs = indexSources(storefront().sources);
  const r = docs[0];
  for (const altered of [{ text: r.text + '增加' }, { line: r.line + 1 }, { offset: 10 }, { doc: 2 }]) {
    assert.deepEqual(audit(docs, { accepted: [{ ...r, ...altered }] }).invalid, [r.id]);
  }
});

test('dependency validation rejects cycles, aliases, unknown inputs and invalid limits', () => {
  const p = playtest();
  assert.deepEqual(
    layersOf(p.agents).map((layer) => layer.map((a) => a.id)),
    [['a1', 'a2'], ['a3']],
  );
  for (const deps of [['a3'], ['a1'], ['a2', 'a2'], ['unknown']]) {
    const copy = structuredClone(p);
    copy.agents[0].deps = deps;
    assert.throws(() => validate(copy));
  }
  assert.throws(() => validate({ ...p, concurrency: 0 }));
  assert.throws(() => validate({ ...p, concurrency: 5 }));
  assert.throws(() => validate({ ...p, sources: [{ name: 'a', text: '长'.repeat(320001) }] }));
});

test('source filters and mandatory phrases are respected before ranking', () => {
  const p = storefront(),
    records = indexSources(p.sources),
    agent = { ...p.agents[1], doc: 1, required: '延期发货' };
  const found = investigate({ records, agent, topic: p.topic });
  assert.ok(found.picks.length > 0);
  assert.ok(found.picks.every((r) => r.doc === 1 && r.text.includes('延期发货')));
  assert.throws(() => investigate({ records, agent: { ...agent, doc: 0 }, topic: p.topic }), {
    code: 'EMPTY_RESULT',
  });
});

test('a second source outside the selected role is still checked for discrepancies', () => {
  const plan = storefront(),
    records = indexSources(plan.sources);
  const a = { ...plan.agents[0], doc: 0, required: '支付订单' };
  const draft = compose([a], { a1: investigate({ records, agent: a, topic: plan.topic }) });
  const check = audit(records, draft);
  assert.equal(check.conflicts.length, 1);
  assert.deepEqual(
    check.conflicts[0].items.map((x) => x.metric.value),
    [1284, 1248],
  );
});

test('real Worker fan-out honors concurrency and merges deterministically', async () => {
  const p = storefront(),
    runs = [];
  for (const concurrency of [1, 2, 3]) {
    const events = [];
    const room = await run({ ...p, concurrency }, { onEvent: (event) => events.push(event) });
    assert.equal(room.status, 'approval', room.message);
    assert.equal(peak(events), concurrency);
    assert.equal(room.trace.filter((t) => t.id === 'editor').length, 1);
    assert.equal(room.trace.filter((t) => t.id === 'verification').length, 2);
    assert.equal(room.values.draft.disputes.length, 1);
    assert.ok(room.values.draft.accepted.every((p) => !p.text.includes('支付订单')));
    assert.equal(room.values.markdown, undefined);
    runs.push(room.values.draft);
  }
  assert.deepEqual(runs[0], runs[1]);
  assert.deepEqual(runs[1], runs[2]);
});

test('the long branch waits for both independent inputs before the final join', async () => {
  const plan = playtest();
  plan.agents.push({
    id: 'a4',
    name: '复审',
    kind: 'facts',
    query: '试玩',
    required: '',
    doc: null,
    limit: 1,
    deps: ['a1', 'a3'],
  });
  const room = await run(plan);
  assert.equal(room.status, 'approval', room.message);
  assert.equal(room.values.findings.a3.inherited, 5);
  assert.equal(room.values.findings.a4.inherited, 4);
  assert.deepEqual(
    room.trace.filter((t) => t.id === 'editor').map((t) => t.id),
    ['editor'],
  );
  const order = room.trace.map((t) => t.id);
  assert.ok(order.indexOf('a4') > order.indexOf('a3'));
  assert.ok(order.indexOf('editor') > order.indexOf('a4'));
});

test('a failed node can change its selection and retry without rerunning successful workers', async () => {
  const p = storefront();
  p.agents[1].required = '仅在未来版本出现的术语';
  const room = await run(p, {});
  assert.equal(room.status, 'error');
  assert.ok(room.failures.a2);
  assert.throws(() => room.retry({ a1: { query: 'bad' } }));
  await room.retry({ a2: { required: '延期发货' } });
  assert.equal(room.status, 'approval', room.message);
  assert.deepEqual(
    room.trace.filter((t) => t.id === 'a2').map((t) => t.status),
    ['error', 'ok'],
  );
  for (const id of ['indexer', 'a1', 'a3', 'editor'])
    assert.equal(room.trace.filter((t) => t.id === id).length, 1);
});

test('cancelling during worker dispatch does not yield a publishable draft', async () => {
  const room = new Newsroom(storefront(), {
    onEvent: (t) => {
      if (t.id === 'a1' && t.status === 'running') room.cancel();
    },
  });
  await room.start();
  assert.equal(room.status, 'cancelled');
  assert.equal(room.values.markdown, undefined);
  assert.throws(() => room.record());
});

test('rejection removes evidence, records a separate manual note, then interrupts again', async () => {
  const room = await run();
  const removed = room.values.draft.accepted[0];
  assert.deepEqual(room.next, ['gate']);
  await assert.rejects(() => room.decide({ type: 'approve', note: '强行加入未核对文字' }));
  await assert.rejects(() => room.decide({ type: 'return', remove: ['X'] }));
  await room.decide({ type: 'return', remove: [removed.id], note: '请复核导出时间。' });
  assert.equal(room.status, 'approval');
  assert.equal(room.values.markdown, undefined);
  assert.equal(room.values.draft.revision, 2);
  await room.decide({ type: 'approve' });
  assert.equal(room.status, 'done');
  const text = room.values.markdown;
  assert.ok(!text.includes(removed.text));
  assert.match(text, /人工审阅意见/);
  assert.match(text, /请复核导出时间/);
  assert.match(text, /待核实的口径差异/);
  assert.ok(!text.split('## 待核实')[0].includes('支付订单'));
  for (const item of room.values.draft.accepted)
    assert.ok(text.includes('[^' + item.id + ']: ' + room.plan.sources[item.doc].name));
  assert.ok(
    room
      .jsonl()
      .trim()
      .split('\n')
      .every((line) => Number.isFinite(JSON.parse(line).duration_ms)),
  );
  await assert.rejects(() => room.decide({ type: 'approve' }));
});

test('bundle replay verifies its content, never reuses a past delivery permission', async () => {
  const room = await run();
  await room.decide({ type: 'return', note: '备注' });
  await room.decide({ type: 'approve' });
  const record = JSON.parse(JSON.stringify(room.record()));
  const restored = await replay(record, local);
  assert.equal(restored.matches, true);
  assert.equal(restored.session.status, 'approval');
  assert.equal(restored.session.values.markdown, undefined);
  record.delivered += '别的内容';
  assert.equal((await replay(record, local)).matches, false);
  record.revisions.push({ type: 'approve' });
  await assert.rejects(() => replay(record, local), /不能代替/);
});

test('model adapter can pick an existing source only and the ledger works without a model', async () => {
  const ranker = { name: 'test', pick: async ({ candidates }) => candidates.at(-1).id };
  const room = await run(storefront(), { ...local, ranker });
  assert.equal(room.status, 'approval');
  const record = room.record();
  assert.equal(Object.keys(record.selection).length, 3);
  assert.ok((await replay(record, local)).matches);
  const bad = await run(storefront(), { ...local, ranker: { pick: async () => 'D99L1C1' } });
  assert.equal(bad.status, 'error');
  assert.equal(bad.values.markdown, undefined);
});

test('two simultaneous failures, corrected separately, preserve every join across concurrency limits', async () => {
  for (const concurrency of [1, 2, 3, 4]) {
    for (const order of [
      ['a2', 'a3'],
      ['a3', 'a2'],
    ]) {
      const plan = storefront();
      plan.concurrency = concurrency;
      plan.agents[1].required = '没有这样的关键词';
      plan.agents[2].required = '没有这样的关键词';
      const room = await run(plan, local);
      assert.equal(room.status, 'error');
      assert.deepEqual(Object.keys(room.failures).sort(), ['a2', 'a3']);
      await room.retry({ [order[0]]: { required: '' } });
      assert.equal(room.status, 'error');
      assert.deepEqual(Object.keys(room.failures), [order[1]]);
      await room.retry({ [order[1]]: { required: '' } });
      assert.equal(room.status, 'approval', room.message);
      assert.deepEqual(room.next, ['gate']);
      for (const id of ['indexer', 'a1', 'a2', 'a3', 'editor']) {
        assert.equal(room.trace.filter((t) => t.id === id && t.status === 'ok').length, 1, id);
      }
      await room.decide({ type: 'approve' });
      assert.equal(room.status, 'done');
      assert.ok((await replay(room.record(), local)).matches);
    }
  }
});

test('a failed dependency resumes on a fresh barrier with successful upstream tools cached', async () => {
  const p = playtest();
  p.agents[0].required = '不存在的第一句';
  p.agents[1].required = '不存在的第二句';
  p.agents[2].required = '不存在的第三句';
  const room = await run(p, {});
  await room.retry({ a1: { required: '' }, a2: { required: '' } });
  assert.equal(room.status, 'error');
  assert.deepEqual(Object.keys(room.failures), ['a3']);
  await room.retry({ a3: { required: '' } });
  assert.equal(room.status, 'approval');
  assert.equal(room.values.findings.a3.inherited, 5);
  assert.ok(room.trace.filter((t) => t.id === 'editor').length === 1);
});

test('Unicode minus signs stay in citations and flag conflicting positive amounts', async () => {
  const p = storefront();
  p.sources = [
    { name: '第一份', text: '首周净利润为 −120 元。' },
    { name: '第二份', text: '首周净利润为 120 元。' },
  ];
  p.agents = [p.agents[0]];
  const room = await run(p);
  const { disputes, accepted } = room.values.draft;
  assert.equal(measure('首周净利润为 − 120 元。').value, -120);
  assert.deepEqual(
    disputes[0].items.map((r) => r.metric.value),
    [-120, 120],
  );
  assert.equal(disputes[0].items[0].text, p.sources[0].text);
  assert.equal(accepted.length, 0);
});

test('reordered JSON object keys preserve replay equality, reordered evidence changes it', async () => {
  const room = await run();
  const record = JSON.parse(
    JSON.stringify(room.record(), (_, v) =>
      v && typeof v === 'object' && !Array.isArray(v) ? Object.fromEntries(Object.entries(v).sort()) : v,
    ),
  );
  assert.equal((await replay(record, local)).matches, true);
  record.draft.accepted.reverse();
  assert.equal((await replay(record, local)).matches, false);
});

test('Shelf Pilot currency prefixes preserve cents, dates and either sign position', () => {
  for (const [amount, value, unit] of [
    ['-¥1,309.21', -1309.21, 'CNY'],
    ['￥−1,309.21', -1309.21, 'CNY'],
    ['− £361,712.98', -361712.98, 'GBP'],
    ['+US$1,234.56', 1234.56, 'USD'],
    ['$-1,234.56', -1234.56, 'USD'],
    ['€12.01', 12.01, 'EUR'],
    ['EUR 12.01', 12.01, 'EUR'],
  ]) {
    const hit = measure('2011-12-06 净额为 ' + amount + '。');
    assert.equal(hit.value, value);
    assert.equal(hit.unit, unit);
    assert.equal(hit.label, '2011-12-06 净额');
  }
  assert.equal(measure('净额为 ￥100。').key, measure('净额为 100 元。').key);
  assert.equal(measure('净额为 -£2.50，上期 £3.00。'), null);
  assert.equal(measure('销售额 ¥132.00，共 3 单。'), null);
});

test('only differing values in the same currency are isolated, including cent differences', async () => {
  const plan = storefront();
  plan.sources = [
    { name: '交易汇总.md', text: '核算 · 净额为 £361,712.98。\n核算 · 净额为 ¥77.20。' },
    { name: '复核.md', text: '核算 · 净额为 −£361,712.98。\n核算 · 净额为 US$10.99。\n核算 · 净额为 €42.45。' },
  ];
  plan.agents = [{ ...plan.agents[0], required: '核算 ·', limit: 5 }];
  const room = await run(plan);
  assert.equal(room.status, 'approval');
  const { accepted, disputes } = room.values.draft;
  assert.equal(disputes.length, 1);
  assert.deepEqual(disputes[0].items.map(i => i.metric.value), [361712.98, -361712.98]);
  assert.deepEqual(accepted.map(r => measure(r.text).unit).sort(), ['CNY', 'EUR', 'USD']);
  assert.ok(disputes[0].items[1].text.includes('−£361,712.98'));
  plan.sources[1].text = '核算 · 净额为 £361,712.97。';
  const changed = await run(plan);
  assert.equal(changed.values.draft.disputes.length, 1);
});

test('source credit survives revisions and signed report replay, without leaking into private data', async () => {
  const credit = 'Chen, D. (2015). Online Retail · UCI · https://doi.org/10.24432/C5BW33 · CC BY 4.0 https://creativecommons.org/licenses/by/4.0/ · 已筛选、去标识并汇总。';
  const plan = storefront();
  plan.agents = [{ ...plan.agents[0], required: '核算 ·', doc: 0 }];
  const source = '# 交易汇总\r\n核算 · 净额为 £361,712.98。\r\n核算 · 销售单共 651 单。';
  plan.sources = [{ name: '交易汇总.md', text: source + '\r\n' + credit + '\r\n' }];
  const room = await run(plan);
  assert.equal(room.status,'approval');
  assert.equal(room.values.markdown, undefined);
  await room.decide({type:'return', remove:[room.values.draft.accepted[0].id]});
  await room.decide({type:'approve'});
  assert.equal(room.values.markdown.split(credit).length,2);
  const result = await replay(room.record(),local);
  assert.ok(result.matches);
  assert.equal(result.session.status,'approval');
  assert.equal(result.session.values.markdown,undefined);
  plan.sources[0].text = source;
  plan.topic = '股票代码 UCI 的自有销售报表';
  const privateRoom = await run(plan);
  await privateRoom.decide({type:'approve'});
  assert.doesNotMatch(privateRoom.values.markdown,/CC BY|C5BW33|Chen, D\./);
});
