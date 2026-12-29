import test from 'node:test'
import assert from 'node:assert/strict'
import {topics} from './lessons.mjs'
import {experiment,reference,jsonl} from './engine.mjs'
import {agentLoop,resolveArg,keywordRank,bm25Rank,contextRun,shouldStoreMemory,memories,chars} from './runtime.mjs'
import {requests,review,approvalKey,schedule,tasks,optimum,goalLoop,cases,evaluate} from './control.mjs'
import {capture,remember,replay,archive,loadArchive} from './records.mjs'
import {benchmarks} from './bench.mjs'
import {diagram,evidence} from './views.mjs'

const lesson=id=>topics.find(t=>t.id===id)
const run=(id,patch={})=>experiment(id,{...lesson(id).reference,...patch})

for(const topic of topics) {
  test(topic.id+' · default challenge fails and reference is reproducible',()=>{
    const original=JSON.stringify(topic)
    const fail=experiment(topic.id,topic.starter)
    assert.ok(!fail.passed)
    assert.ok(!experiment(topic.id,topic.fault).passed)
    const result=reference(topic.id)
    assert.ok(result.passed)
    assert.deepEqual(result,reference(topic.id))
    assert.equal(JSON.stringify(topic),original)
    const events=jsonl(result).trim().split('\n').map(line=>JSON.parse(line))
    assert.equal(events.length,result.trace.length)
    for (const event of events) {
      assert.ok(event.name && event.start_ms>=0 && event.duration_ms>0)
      assert.ok(['ok','error'].includes(event.status))
      assert.equal(event.lesson,topic.id)
      assert.ok(event.simulated)
    }
  })
}

test('tool loop batches observations and decides again from a failure',()=>{
  const result=agentLoop({
    prompt:'recover',limit:3,
    handlers:new Map([['inc',({n})=>n+1]]),
    decide(messages){
      if(messages.length===1)return [
        {id:'a',type:'tool_use',name:'inc',input:{n:3}},
        {id:'b',type:'tool_use',name:'unknown',input:{}}
      ]
      const answer=messages.at(-1).content
      if(answer[1]?.is_error)return [{id:'c',type:'tool_use',name:'inc',input:{n:answer[0].content}}]
      return [{type:'text',text:answer[0].content}]
    }
  })
  assert.equal(result.answer,5)
  assert.deepEqual(result.messages.map(m=>m.role),['user','assistant','user','assistant','user','assistant'])
  assert.deepEqual(result.turns.map(t=>t.result.tool_use_id),['a','b','c'])
})

test('unregistered calls stay inert, repeated ids rejected, runaway policy stops',()=>{
  const make=decide=>agentLoop({prompt:'test',limit:2,handlers:new Map(),decide})
  const call=id=>({id,type:'tool_use',name:'constructor',input:{}})
  const blocked=make(m=>[call(String(m.length))])
  assert.equal(blocked.stop,'limit')
  assert.ok(blocked.turns.every(t=>t.result.is_error))
  assert.throws(()=>make(()=>[call('a')]),/重复/)
  assert.equal(resolveArg('$1.constructor',blocked.messages),null)
  assert.equal(resolveArg('$1.field.nested',blocked.messages),null)
})

test('hard-coded answer or stock code cannot pass the catalog variants',()=>{
  for(const [i,arg] of [[2,'23'],[1,'M17'],[2,'$2.locked'],[0,'雾松']]){
    const steps=structuredClone(lesson('tools').reference.steps)
    steps[i].arg=arg
    assert.equal(run('tools',{steps}).passed,false)
  }
  assert.equal(run('tools',{limit:2}).data.stop,'limit')
})

test('user text in the visual and evidence is escaped',()=>{
  const steps=structuredClone(lesson('tools').reference.steps)
  steps[2].arg='<img src=x>'
  const result=run('tools',{steps})
  for(const s of [diagram(result,2),evidence(result)]) {
    assert.ok(!s.includes('<img src=x>'))
    assert.ok(s.includes('&lt;img src=x&gt;'))
  }
})

test('keyword rank is stable; BM25 favors a rare term and handles empty queries',()=>{
  const docs=[{id:'b',title:'库存 发货',body:''},{id:'a',title:'库存 商品',body:''}]
  assert.deepEqual(keywordRank(docs,'库存 库存').map(r=>r.id),['a','b'])
  assert.equal(bm25Rank(docs,'库存发货')[0].id,'b')
  assert.deepEqual(bm25Rank(docs,'!'),[])
  const single=bm25Rank([{id:'1',title:'库存',body:''}],'库存')[0]
  assert.ok(Math.abs(single.score-Math.log(4/3))<1e-9)
  assert.equal(run('rag',{active:false}).data.stale,true)
  assert.equal(run('rag',{k:1}).data.recall,.5)
  assert.equal(run('rag',{k:3}).passed,false)
})

test('memory writes reject temporary or duplicate notes; archiving preserves evidence',()=>{
  assert.equal(chars('杯🍵'),2)
  assert.ok(!shouldStoreMemory(memories[1],[]))
  assert.ok(!shouldStoreMemory(memories[2],[memories[0]]))
  assert.ok(!shouldStoreMemory(memories[3],[]))
  const initial=contextRun({...lesson('context').reference,method:'all'})
  const compressed=run('context').data
  assert.equal(compressed.used,111)
  assert.deepEqual(compressed.stored.map(r=>r.name),['发货限制','格式'])
  for (const block of initial.blocks.filter(b=>b.result&&!b.unread)) assert.equal(compressed.stash[block.id],block.result)
  assert.equal(compressed.stash.t3,undefined)
  assert.equal(compressed.blocks.at(-1).result,initial.blocks.at(-1).result)
  assert.ok(!run('context',{budget:100}).passed)
})

test('permission is bound to an individual request and current policy',()=>{
  const config=lesson('gate').reference
  const result=run('gate')
  assert.ok(result.waiting)
  assert.equal(result.data.journal.length,0)
  const key=result.waiting.key
  const approved=experiment('gate',config,{[key]:'approve'})
  assert.ok(approved.passed)
  assert.deepEqual(approved.data.journal,[{sku:'M17',percent:12,verified:true}])
  const rejected=experiment('gate',config,{[key]:'reject'})
  assert.equal(rejected.data.journal.length,0)
  const changed=experiment('gate',{...config,cap:15},{[key]:'approve'})
  assert.equal(changed.waiting.id,'P2')
  assert.equal(changed.data.journal.length,0)
  for (const patch of [{id:'new'},{percent:8},{sku:'X'}]) {
    assert.notEqual(approvalKey({...requests[1],...patch},config),key)
  }
  assert.equal(review(requests[2],config).kind,'deny')
  assert.equal(review(requests[3],config).kind,'deny')
  assert.equal(review({name:'read',sku:'outside'},config).kind,'deny')
  assert.throws(()=>capture(result),/待批/)
})

test('schedules never overlap within a lane and respect all dependencies',()=>{
  for (const policy of ['fifo','short','critical','custom']) {
    for (const workers of [1,2,3]) {
      const d=schedule(tasks,{policy,workers,order:'FBCDEA'})
      for(const job of d.jobs) {
        const predecessors=d.jobs.filter(t=>job.deps.includes(t.id))
        assert.ok(predecessors.every(p=>p.end<=job.start))
        const siblings=d.jobs.filter(t=>t.lane===job.lane&&t!==job)
        assert.ok(siblings.every(t=>t.end<=job.start||t.start>=job.end))
      }
      assert.ok(d.elapsed>=d.lowerBound)
      assert.ok(d.elapsed>=optimum(tasks,workers))
    }
  }
  assert.equal(optimum(tasks,1),2100)
  assert.equal(optimum(tasks,2),1300)
  assert.ok(run('parallel',{policy:'custom',order:'CBADEF'}).passed)
  assert.throws(()=>run('parallel',{policy:'custom',order:'AACDEF'}),/优先序/)
})

test('oracle permits strategic waiting and rejects cycles or missing edges',()=>{
  // Two jobs can run at once. Starting both immediately delays the split.
  const graph=[
    {id:'A',ms:1,deps:[]},{id:'B',ms:4,deps:[]},
    {id:'C',ms:2,deps:['A']},{id:'D',ms:2,deps:['A']},
    {id:'E',ms:5,deps:['C','D']}
  ]
  assert.equal(optimum(graph,2),8)
  assert.equal(schedule(graph,{workers:2,policy:'critical',order:''}).elapsed,10)
  graph[0].deps=['E']
  assert.throws(()=>optimum(graph,2),/依赖环/)
  graph[0].deps=['X']
  assert.throws(()=>optimum(graph,2),/缺失依赖/)
})

test('repair uses public samples only and stops on success, loop or budget',()=>{
  const initial=lesson('goal').reference
  const result=goalLoop(initial)
  assert.deepEqual(result.history.map(s=>s.correct),[2,3,4,5,6])
  assert.equal(result.validation.correct,4)
  assert.equal(goalLoop({...initial,strategy:'first'}).stop,'cycle')
  assert.equal(goalLoop({...initial,rounds:3}).stop,'budget')
  assert.equal(goalLoop({...initial,strategy:'off'}).stop,'disabled')
  for(const item of result.history){
    assert.equal(item.rows.length,cases.length)
    assert.ok(item.rows.every(r=>r.id.startsWith('T')))
    assert.equal(item.correct,evaluate(item.rule).correct)
  }
})

test('progress keeps a passing record, restores by computation and rejects tampering',()=>{
  const approval=lesson('gate').reference
  const votes={[approvalKey(requests[1],approval)]:'approve'}
  let history=[capture(reference('gate'),votes)]
  for(let i=0;i<15;i++)history=remember(history,capture(experiment('gate',lesson('gate').starter)))
  assert.equal(history.length,8)
  const doc=archive(history)
  const restored=loadArchive(JSON.stringify(doc))
  assert.ok(replay(restored[0]).passed)
  assert.deepEqual(restored,history)
  doc.records[1].passed=true
  assert.throws(()=>loadArchive(JSON.stringify(doc)),/不一致/)
  assert.throws(()=>loadArchive('[]'))
})

test('invalid controls are rejected before execution',()=>{
  for(const patch of [{k:1.1},{query:''},{algorithm:'unsafe'},{active:1}]){
    assert.throws(()=>run('rag',patch))
  }
  assert.throws(()=>run('tools',{steps:[{tool:'name'}]}))
  assert.throws(()=>run('goal',{rounds:2000}))
})

test('controlled comparisons include a counterexample to the stronger ranking method',()=>{
  const results=benchmarks()
  const [word,bm]=results.retrieval
  assert.deepEqual([word.solved,bm.solved],[6,8])
  assert.ok(word.trials.some((trial,i)=>trial.hits>bm.trials[i].hits))
  assert.deepEqual(results.schedule.distribution,{1300:480,1500:240})
  assert.equal(results.repair.at(-1).validation,4)
  assert.deepEqual(results.context.map(r=>r.used),[251,31,111])
})
