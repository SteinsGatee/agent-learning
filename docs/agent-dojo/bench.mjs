import {retrieve, contextRun} from './runtime.mjs'
import {tasks, schedule, optimum, goalLoop} from './control.mjs'
import {topics} from './lessons.mjs'

// This is a controlled teaching suite, not a model leaderboard.
export const queries=[
  '海外订单退货期限和运费',
  '海外订单 退货 期限 运费',
  '海外退货的运费和期限',
  '海外订单签收几天内申请退货运费谁付',
  '海外订单 退货',
  '退货 期限 运费',
  '海外 退货 退货 期限 运费',
  '海外订单 退货 期限 非质量问题 运费',
  '海外订单 退货 非质量问题',
  '境外订单退货期限，运费怎么承担'
]

// All prompts represent the same underlying question, including the deliberately
// underspecified ones. Use the same five current documents for both rankers.
export function retrievalBench(){
  return ['keywords','bm25'].map(algorithm=>{
    const trials=queries.map(query=>{
      const d=retrieve({query,algorithm,active:true,k:2})
      return {query,results:d.chosen.map(doc=>doc.id),hits:Math.round(d.recall*2)}
    })
    return {algorithm,solved:trials.filter(t=>t.hits===2).length,hits:trials.reduce((s,t)=>s+t.hits,0),trials}
  })
}

function* priorities(prefix,remaining) {
  if(!remaining.length){yield prefix;return}
  for(let i=0;i<remaining.length;i++){
    yield* priorities(prefix+remaining[i],remaining.slice(0,i).concat(remaining.slice(i+1)))
  }
}

export function dispatchBench(){
  const optimal=optimum(tasks,2)
  const distribution={}
  for(const order of priorities('',tasks.map(t=>t.id))){
    const plan=schedule(tasks,{workers:2,policy:'custom',order})
    distribution[plan.elapsed]=(distribution[plan.elapsed]??0)+1
  }
  return {optimal,distribution}
}

export function contextBench(){
  const {reference}=topics.find(t=>t.id==='context')
  return ['all','cut','archive'].map(method=>{
    const d=contextRun({...reference,method})
    return {method,used:d.used,retained:d.blocks.map(b=>b.id),intact:d.intact,within:d.used<=reference.budget}
  })
}

export function goalBench(){
  const {starter}=topics.find(t=>t.id==='goal')
  return ['off','first','best'].map(strategy=>{
    const d=goalLoop({...starter,strategy})
    return {strategy,stop:d.stop,rounds:d.history.length,
      public:d.history.at(-1).correct,validation:d.validation.correct}
  })
}

export function benchmarks(){
  return {retrieval:retrievalBench(),context:contextBench(),schedule:dispatchBench(),repair:goalBench()}
}
