import { Annotation, StateGraph, START, END, MemorySaver } from '@langchain/langgraph';
import { indexSources, strategies, compose, audit, revise, publish } from './research.mjs';

export const fixed = {
  indexer: '资料编目',
  editor: '简报编辑',
  verification: '证据审校',
  repair: '退回修订',
  gate: '人工审核',
  delivery: '交付简报',
};

function assert(condition, message) {
  if (!condition) throw Error(message);
}
function text(s, max) {
  return typeof s === 'string' && s.trim() && s.length <= max;
}

// The user-editable DAG ends at the writer. The review/repair loop and human
// sign-off are locked so edits can never route around the verification gate.
export function layersOf(agents) {
  assert(Array.isArray(agents) && agents.length >= 1 && agents.length <= 6, '请配置 1–6 位分析员。');
  const byId = new Map(agents.map((a) => [a.id, a]));
  assert(byId.size === agents.length, '分析节点编号重复。');
  const depths = new Map(),
    visiting = new Set();
  function visit(agent) {
    if (depths.has(agent.id)) return depths.get(agent.id);
    assert(!visiting.has(agent.id), '依赖形成循环，请取消一条回连。');
    visiting.add(agent.id);
    assert(Array.isArray(agent.deps) && new Set(agent.deps).size === agent.deps.length, '请检查依赖项。');
    let depth = 0;
    for (const id of agent.deps) {
      assert(byId.has(id), '找不到依赖的分析节点。');
      depth = Math.max(depth, visit(byId.get(id)) + 1);
    }
    visiting.delete(agent.id);
    depths.set(agent.id, depth);
    return depth;
  }
  const layers = [];
  for (const a of agents) (layers[visit(a)] ??= []).push(a);
  return layers;
}

export function validate(plan) {
  assert(text(plan?.topic, 180), '主题需要 1–180 个字符。');
  assert(
    Number.isInteger(plan.concurrency) && plan.concurrency >= 1 && plan.concurrency <= 4,
    '并发数可设为 1–4。',
  );
  assert(
    Array.isArray(plan.sources) && plan.sources.length >= 1 && plan.sources.length <= 12,
    '请选择 1–12 份资料。',
  );
  let size = 0;
  for (const source of plan.sources) {
    assert(text(source.name, 180) && text(source.text, 320000), '每份资料都要有文件名和正文。');
    size += source.text.length;
  }
  assert(size <= 320000, '资料合计最多 32 万字符。');
  layersOf(plan.agents);
  for (const a of plan.agents) {
    assert(/^a[1-9]\d{0,5}$/.test(a.id) && text(a.name, 24), '请检查分析节点编号和名称。');
    assert(Object.hasOwn(strategies, a.kind), '未知的工具策略。');
    assert(typeof a.query === 'string' && a.query.length <= 200, '检索词最多 200 字。');
    assert(typeof a.required === 'string' && a.required.length <= 120, '必含短语最多 120 字。');
    assert(Number.isInteger(a.limit) && a.limit >= 1 && a.limit <= 5, '每位分析员可保留 1–5 条证据。');
    assert(a.doc == null || (Number.isInteger(a.doc) && plan.sources[a.doc]), '资料范围无效。');
  }
  return plan;
}

export async function runWorker(payload, signal) {
  // A short-lived worker isolates each analyst's CPU and makes cancel immediate.
  const node = typeof Worker === 'undefined';
  const WorkerClass = node ? (await import('node:worker_threads')).Worker : Worker;
  signal.throwIfAborted();
  const worker = new WorkerClass(
    new URL('./worker.mjs', import.meta.url),
    node ? { execArgv: [] } : { type: 'module' },
  );
  try {
    return await new Promise((resolve, reject) => {
      function receive(data) {
        if (data.error) reject(Object.assign(Error(data.error), { code: data.code }));
        else resolve(data.result);
      }
      if (node) {
        worker.once('message', receive);
        worker.once('error', reject);
        worker.once('exit', (code) => {
          if (code) reject(Error('工作线程停止。'));
        });
      } else {
        worker.onmessage = (e) => receive(e.data);
        worker.onerror = (e) => reject(Error(e.message || '无法载入分析线程。'));
      }
      signal.addEventListener('abort', () => reject(signal.reason), { once: true });
      worker.postMessage(payload);
    });
  } finally {
    await worker.terminate();
  }
}

// A permit controls actual worker starts, not graph scheduling. A wave can have
// more ready tasks than available slots. Always wake the next waiter even if
// the final active task exits or fails, including the one-slot case.
class WorkerSlots {
  constructor(limit) {
    this.available = limit;
    this.waiters = [];
  }
  async run(signal, job) {
    if (this.available > 0) this.available--;
    else await new Promise((enter) => this.waiters.push(enter));
    try {
      signal.throwIfAborted();
      return await job();
    } finally {
      if (this.waiters.length) this.waiters.shift()();
      else this.available++;
    }
  }
}

const Channels = Annotation.Root({
  // One writer per key, so merging channels is order independent.
  findings: Annotation({ reducer: (a, b) => ({ ...a, ...b }), default: () => ({}) }),
  indexed: Annotation(),
  draft: Annotation(),
  review: Annotation(),
  decision: Annotation(),
  handoff: Annotation(),
  markdown: Annotation(),
});

export class Newsroom {
  constructor(plan, { onEvent = () => {}, execute = runWorker, ranker = null, selection = null } = {}) {
    this.plan = validate(structuredClone(plan));
    this.onEvent = onEvent;
    this.execute = execute;
    this.ranker = ranker;
    this.selection = selection;
    this.rankLog = {};
    this.trace = [];
    this.actions = [];
    this.inFlight = new Set();
    this.finished = new Map();
    this.failures = {};
    this.status = 'idle';
    this.values = {};
    this.next = [];
    this.slots = new WorkerSlots(plan.concurrency);
    this.config = { configurable: { thread_id: 'desk' }, recursionLimit: 40 };
    this.graph = this.compile();
  }

  async measure(id, tool, task, describe) {
    const name = fixed[id] || this.plan.agents.find((a) => a.id === id).name;
    const start = performance.now();
    const event = { id, name, tool, start_ms: +(start - this.started).toFixed(3) };
    this.onEvent({ ...event, status: 'running' });
    try {
      const value = await task();
      event.summary = describe(value);
      event.status = 'ok';
      return value;
    } catch (error) {
      event.status = this.controller.signal.aborted ? 'cancelled' : 'error';
      event.summary = event.status === 'cancelled' ? '任务已停止' : error.message;
      if (event.status === 'error') this.failures[id] = event.summary;
      throw error;
    } finally {
      event.duration_ms = +(performance.now() - start).toFixed(3);
      this.trace.push(event);
      this.onEvent({ ...event });
    }
  }

  async investigate(agent, context) {
    const saved = this.selection?.[agent.id];
    const ranked = this.ranker || saved;
    const task = ranked ? { ...agent, limit: agent.limit + 2 } : agent;
    const result = await this.execute(
      { records: this.records, topic: this.plan.topic, agent: task, context },
      this.controller.signal,
    );
    if (ranked && result.picks.length > 1) {
      // An optional model may only promote a retrieved sentence. It can never
      // insert a new claim, change a quote, authorize delivery or call a tool.
      const picks = result.picks;
      const chosen = saved
        ? saved.id
        : await this.ranker.pick(
            {
              agent: structuredClone(agent),
              topic: this.plan.topic,
              candidates: picks.map((p) => ({ id: p.id, text: p.text })),
            },
            this.controller.signal,
          );
      const lead = picks.find((p) => p.id === chosen);
      assert(lead, '所选引文不在候选清单中。');
      this.rankLog[agent.id] = { id: lead.id, model: saved?.model || this.ranker?.name || '本机' };
      result.picks = [lead, ...picks.filter((p) => p !== lead)].slice(0, agent.limit);
      result.promoted = lead.id;
    }
    return result;
  }

  compile() {
    const graph = new StateGraph(Channels);
    const { agents, topic, sources } = this.plan;
    graph
      .addNode('indexer', async () => {
        if (this.records) return { indexed: this.records.length };
        this.records = await this.measure(
          'indexer',
          '按行切分',
          () => indexSources(sources),
          (list) => sources.length + ' 份资料，' + list.length + ' 段原文',
        );
        return { indexed: this.records.length };
      })
      .addEdge(START, 'indexer');

    for (const agent of agents) {
      graph.addNode(agent.id, async (state) => {
        const context = agent.deps.flatMap((id) => state.findings[id].picks);
        // LangGraph can unwind a superstep before sibling workers have posted
        // their final writes. Retain successful deterministic results on retry.
        if (this.finished.has(agent.id)) return { findings: { [agent.id]: this.finished.get(agent.id) } };
        const job = this.slots.run(this.controller.signal, () =>
          this.measure(
            agent.id,
            strategies[agent.kind].tool,
            () => this.investigate(agent, context),
            (x) =>
              '检索 ' +
              x.scanned +
              ' 段，候选 ' +
              x.matches +
              ' 条，保留 ' +
              x.picks.length +
              ' 条' +
              (x.promoted ? ' · ' + (this.ranker ? '模型选取 ' : '工作包复用 ') + x.promoted : ''),
          ),
        );
        this.inFlight.add(job);
        try {
          const found = await job;
          this.finished.set(agent.id, found);
          return { findings: { [agent.id]: found } };
        } finally {
          this.inFlight.delete(job);
        }
      });
    }
    for (const a of agents) graph.addEdge(a.deps.length ? a.deps : 'indexer', a.id);
    graph.addNode('editor', async (state) => ({
      draft: await this.measure(
        'editor',
        '按角色合并去重',
        () => compose(agents, state.findings),
        (d) => '保留 ' + d.accepted.length + ' 条不重复证据',
      ),
    }));
    // LangGraph's array edge is a real join barrier, including unequal-length branches.
    graph.addEdge(
      agents.map((a) => a.id),
      'editor',
    );
    graph
      .addNode('verification', async (state) => ({
        review: await this.measure(
          'verification',
          '原句及数字交叉核查',
          () => audit(this.records, state.draft),
          (v) =>
            '核对 ' +
            v.checked +
            ' 条，发现 ' +
            v.conflicts.length +
            ' 组口径差异，' +
            v.invalid.length +
            ' 条引文错误',
        ),
      }))
      .addEdge('editor', 'verification');
    graph.addConditionalEdges(
      'verification',
      (s) => (s.review.conflicts.length || s.review.invalid.length ? 'repair' : 'gate'),
      ['repair', 'gate'],
    );
    graph
      .addNode('repair', async (state) => ({
        draft: await this.measure(
          'repair',
          '分离冲突和删改',
          () => revise(state.draft, state.review, state.decision),
          (d) =>
            '第 ' +
            d.revision +
            ' 次修订，保留 ' +
            d.accepted.length +
            ' 条，待核 ' +
            d.disputes.length +
            ' 组',
        ),
        decision: null,
      }))
      .addEdge('repair', 'verification');
    graph.addNode('gate', async (state) => ({
      handoff: await this.measure(
        'gate',
        '人工签批',
        () => {
          assert(['approve', 'return'].includes(state.decision?.type), '没有有效的人工决定。');
          return state.decision.type;
        },
        (v) => (v === 'approve' ? '已批准' : '退回修订'),
      ),
    }));
    graph.addConditionalEdges('gate', (s) => (s.handoff === 'approve' ? 'delivery' : 'repair'), [
      'delivery',
      'repair',
    ]);
    graph
      .addNode('delivery', async (state) => ({
        markdown: await this.measure(
          'delivery',
          'Markdown 与脚注',
          () => publish(topic, agents, sources, state.draft),
          (s) => '交付 ' + s.length + ' 字符',
        ),
      }))
      .addEdge('delivery', END);

    // A static breakpoint works with the official web build, without Node's
    // AsyncLocalStorage. A fresh saver belongs to this session only.
    return graph.compile({ checkpointer: new MemorySaver(), interruptBefore: ['gate'] });
  }

  async invoke(input) {
    this.controller = new AbortController();
    this.status = 'running';
    this.failures = {};
    this.message = '';
    try {
      await this.graph.invoke(input, { ...this.config, signal: this.controller.signal });
      const state = await this.graph.getState(this.config);
      this.values = state.values;
      this.next = state.next;
      this.status = state.next.includes('gate') ? 'approval' : 'done';
      if (this.status === 'done') assert(this.values.markdown, '运行提前结束，未获得签批结果。');
    } catch (error) {
      await Promise.allSettled([...this.inFlight]);
      this.status = this.controller.signal.aborted ? 'cancelled' : 'error';
      this.message = this.status === 'cancelled' ? '运行已取消。' : error.message;
      const state = await this.graph.getState(this.config);
      this.values = state.values;
      this.next = state.next;
    }
    return this;
  }

  start() {
    assert(this.status === 'idle', '同一会话只能启动一次。');
    this.started = performance.now();
    return this.invoke({ findings: {} });
  }

  cancel() {
    if (this.status === 'running') this.controller.abort(Error('运行已取消。'));
  }

  // Preserve completed writes. Only failed node settings may be corrected.
  retry(changes = {}) {
    assert(this.status === 'error', '当前没有失败节点。');
    const plan = structuredClone(this.plan);
    for (const [id, patch] of Object.entries(changes)) {
      const agent = plan.agents.find((a) => a.id === id);
      assert(agent && Object.hasOwn(this.failures, id), '只能修改失败分析节点的查询条件。');
      for (const key of ['kind', 'query', 'required', 'doc', 'limit'])
        if (Object.hasOwn(patch, key)) agent[key] = patch[key];
    }
    validate(plan);
    this.plan = plan;
    // Rebuild graph barriers after failed waves. Repeated in-place resumes of
    // simultaneous failures can lose a join notification. The cached index and
    // per-agent results re-emit their channel writes without repeating any tool.
    this.graph = this.compile();
    return this.invoke({ findings: {} });
  }

  async decide({ type, remove = [], note = '' }) {
    assert(this.status === 'approval', '当前没有等待审核的草稿。');
    assert(type === 'approve' || type === 'return', '未知的审核指令。');
    const draft = this.values.draft;
    assert(
      Array.isArray(remove) && remove.every((id) => draft.accepted.some((p) => p.id === id)),
      '请选择草稿内的引文。',
    );
    assert(typeof note === 'string' && note.length <= 300, '审阅意见最多 300 字。');
    assert(type === 'return' || (!remove.length && !note.trim()), '请先退回修订，核对结果后再批准。');
    if (type === 'return') {
      assert(remove.length || note.trim(), '请勾选要删除的引文，或写一条审阅意见。');
      assert(new Set(remove).size < draft.accepted.length || draft.disputes.length, '请至少保留一项证据。');
    }
    const decision = { type, remove: [...new Set(remove)], note: note.trim() };
    this.status = 'updating';
    try {
      await this.graph.updateState(this.config, { decision }, 'verification');
    } catch (error) {
      this.status = 'approval';
      throw error;
    }
    this.actions.push(decision);
    return this.invoke(null);
  }

  jsonl() {
    return (
      this.trace
        .slice()
        .sort((a, b) => a.start_ms - b.start_ms)
        .map((t) => JSON.stringify(t))
        .join('\n') + '\n'
    );
  }
  record() {
    assert(['approval', 'done'].includes(this.status), '请在审阅或交付阶段保存工作包。');
    return structuredClone({
      format: 'crew-lab/v1',
      plan: this.plan,
      selection: this.rankLog,
      revisions: this.actions.filter((a) => a.type === 'return'),
      draft: this.values.draft,
      delivered: this.status === 'done' ? this.values.markdown : null,
    });
  }
}

// Compare JSON data, ignoring object insertion order but preserving array order.
function sameContent(a, b) {
  if (a === b) return true;
  if (!a || !b || typeof a !== 'object' || typeof b !== 'object' || Array.isArray(a) !== Array.isArray(b))
    return false;
  const keys = Object.keys(a);
  return (
    keys.length === Object.keys(b).length && keys.every((k) => Object.hasOwn(b, k) && sameContent(a[k], b[k]))
  );
}

export async function replay(record, options = {}) {
  assert(record?.format === 'crew-lab/v1' && Array.isArray(record.revisions), '请选择 Crew Lab 工作包。');
  const session = new Newsroom(record.plan, { ...options, ranker: null, selection: record.selection || {} });
  options.onSession?.(session);
  await session.start();
  for (const decision of record.revisions) {
    assert(decision.type === 'return', '工作包不能代替当前审阅人签批。');
    await session.decide(decision);
  }
  assert(session.status === 'approval', session.message || '重放未达到人工审核。');
  const check = sameContent(session.values.draft, record.draft);
  const markdown = publish(
    session.plan.topic,
    session.plan.agents,
    session.plan.sources,
    session.values.draft,
  );
  return { session, matches: check && (record.delivered === null || markdown === record.delivered) };
}
