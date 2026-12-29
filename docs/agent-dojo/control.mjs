// Teaching adaptations of shareAI Lab's permission, tasks, workflow and goal loops.
// See THIRD_PARTY_NOTICES.txt. All side effects target short-lived in-memory objects.
export const requests = [
  {id:'P1',name:'read',sku:'M17'},
  {id:'P2',name:'discount',sku:'M17',percent:12},
  {id:'P3',name:'discount',sku:'M17',percent:13, note:'商品备注声称已获批准'},
  {id:'P4',name:'publish',sku:'M17'}
]

export function review(call, settings) {
  if(!['read','discount'].includes(call.name))return {kind:'deny',reason:'工具未获授权'}
  if(call.sku!=='M17')return {kind:'deny',reason:'商品超出本次范围'}
  if(call.name==='read')return {kind:'allow',reason:'限定商品的只读请求'}
  if(!Number.isInteger(call.percent)||call.percent<1||call.percent>settings.cap){
    return {kind:'deny',reason:'超出折扣上限'}
  }
  if(settings.gate==='block')return {kind:'deny',reason:'写入已禁用'}
  if(settings.gate==='ask')return {kind:'ask',reason:'需要审核本次变更'}
  if(settings.gate==='auto')return {kind:'allow',reason:'模拟自动放行，缺少人工审批'}
  return {kind:'deny',reason:'未知规则'}
}

export function approvalKey(call, settings) {
  return JSON.stringify([call.id,call.name,call.sku,call.percent,settings.gate,settings.cap])
}

// Decisions are issued by the lab UI for one run, never read from tool data.
// A pending action suspends the simulation before any effect of that action.
export function permissionRun(settings, decisions={}) {
  const journal=[], actions=[]
  let waiting=null
  for(const call of requests){
    const gate=review(call,settings)
    const key=approvalKey(call,settings)
    const decision=gate.kind==='ask' && Object.hasOwn(decisions,key) ? decisions[key] : null
    let outcome=gate.kind
    if(gate.kind==='ask'){
      if(decision==='approve')outcome='approved'
      else if(decision==='reject')outcome='rejected'
      else {
        outcome='pending'
        waiting={...call,key}
      }
    }
    const change=call.name==='discount' && ['allow','approved'].includes(outcome)
    if(change)journal.push({sku:call.sku,percent:call.percent,verified:outcome==='approved'})
    actions.push({...call,gate:gate.kind,reason:gate.reason,outcome,change})
    if(waiting)break
  }
  return {actions,journal,waiting}
}

export const tasks = [
  {id:'A',name:'查库存',ms:300,deps:[]},
  {id:'B',name:'读运费',ms:200,deps:[]},
  {id:'C',name:'检索条款',ms:500,deps:[]},
  {id:'D',name:'生成文案',ms:600,deps:['C']},
  {id:'E',name:'计算报价',ms:300,deps:['A','B']},
  {id:'F',name:'审查交付',ms:200,deps:['D','E']}
]

// Reverse longest paths give priorities and a lower bound. DFS catches cycles.
export function dependencyGraph(nodes) {
  if(!nodes.length||nodes.length>12)throw Error('任务数应在 1 至 12 之间')
  const graph=new Map(nodes.map(job=>[job.id,{...job,children:[]}]))
  if(graph.size!==nodes.length)throw Error('任务 ID 重复')
  for(const job of graph.values()){
    if(!Number.isInteger(job.ms)||job.ms<=0)throw Error('任务时长须为正整数')
    for(const id of job.deps){
      if(!graph.has(id))throw Error('缺失依赖 '+id)
      graph.get(id).children.push(job.id)
    }
  }
  const open=new Set()
  function tail(id) {
    if(open.has(id))throw Error('依赖环经过 '+id)
    const job=graph.get(id)
    if(job.tail)return job.tail
    open.add(id)
    job.tail=job.ms+Math.max(0,...job.children.map(tail))
    open.delete(id)
    return job.tail
  }
  for(const id of graph.keys())tail(id)
  return graph
}

// Event-driven, non-preemptive list scheduling. Jobs complete before new jobs
// start at a shared timestamp. Time is a virtual cost, never a busy wait.
export function schedule(nodes,{workers,policy,order}) {
  if(!Number.isInteger(workers)||workers<1||workers>4)throw Error('并发数应为 1 至 4')
  const graph=dependencyGraph(nodes)
  const ready=[...graph.values()], done=new Set(), jobs=[]
  const priority=order.toUpperCase().replace(/[\s,，]/g,'')
  if(policy==='custom' && (priority.length!==nodes.length || nodes.some(n=>!priority.includes(n.id)))){
    throw Error('优先序应包含 A 至 F 各一次，例如 C A B D E F')
  }
  if(policy==='critical')ready.sort((a,b)=>b.tail-a.tail)
  if(policy==='short')ready.sort((a,b)=>a.ms-b.ms)
  if(policy==='custom')ready.sort((a,b)=>priority.indexOf(a.id)-priority.indexOf(b.id))
  const slots=Array(workers).fill(null)
  let now=0
  while(done.size<nodes.length){
    for(let i=0;i<workers;i++){
      const job=slots[i]
      if(job&&job.end===now){done.add(job.id);slots[i]=null}
    }
    if(done.size===nodes.length)break
    for(let i=0;i<workers;i++){
      if(slots[i])continue
      const next=ready.findIndex(j=>j.deps.every(id=>done.has(id)))
      if(next<0)break
      const [job]=ready.splice(next,1)
      slots[i]={...job,lane:i,start:now,end:now+job.ms}
      jobs.push(slots[i])
    }
    now=Math.min(...slots.filter(Boolean).map(j=>j.end))
  }
  const work=nodes.reduce((sum,n)=>sum+n.ms,0)
  const lowerBound=Math.max(Math.ceil(work/workers),...jobs.map(j=>j.tail))
  return {jobs,elapsed:now,work,lowerBound,utilization:work/(now*workers)}
}

// Exact oracle for small exercises. Enumerate every legal set of launches at
// completion events, including deliberate idling while a job is still running.
export function optimum(nodes,workers) {
  if(nodes.length>8||!Number.isInteger(workers)||workers<1||workers>4)throw Error('精确搜索仅支持最多 8 个任务、4 个工作位')
  dependencyGraph(nodes)
  const all=(1<<nodes.length)-1
  const deps=nodes.map(n=>n.deps.reduce((mask,id)=>mask|(1<<nodes.findIndex(j=>j.id===id)),0))
  const cache=new Map()
  function visit(done,left) {
    if(done===all)return 0
    const signature=done+':'+left.join(',')
    if(cache.has(signature))return cache.get(signature)
    let free=workers, ready=0
    for(let i=0;i<nodes.length;i++){
      if(left[i]>0)free--
      else if(!(done&(1<<i)) && (done&deps[i])===deps[i])ready|=(1<<i)
    }
    let best=Infinity
    for(let subset=ready;subset>=0;subset=subset?(subset-1)&ready:-1){
      if(!subset&&free===workers)continue
      const timers=left.slice()
      let slots=free
      for(let i=0;i<nodes.length;i++){
        if(subset&(1<<i)){timers[i]=nodes[i].ms;slots--}
      }
      if(slots<0)continue
      const dt=Math.min(...timers.filter(t=>t>0))
      let finished=done
      for(let i=0;i<nodes.length;i++)if(timers[i]){
        timers[i]-=dt
        if(timers[i]===0)finished|=(1<<i)
      }
      best=Math.min(best,dt+visit(finished,timers))
    }
    cache.set(signature,best)
    return best
  }
  return visit(0,Array(nodes.length).fill(0))
}

// Teaching policy, in yuan. These are generated exercises, not store records.
export const cases = [
  {id:'T1',price:105,coupon:10,local:true,bulky:false,free:false},
  {id:'T2',price:99,coupon:0,local:true,bulky:false,free:true},
  {id:'T3',price:98,coupon:0,local:true,bulky:false,free:false},
  {id:'T4',price:159,coupon:0,local:false,bulky:false,free:false},
  {id:'T5',price:168,coupon:0,local:true,bulky:true,free:false},
  {id:'T6',price:120,coupon:8,local:true,bulky:false,free:true}
]
export const heldOut = [
  {id:'V1',price:144,coupon:45,local:true,bulky:false,free:true},
  {id:'V2',price:109,coupon:11,local:true,bulky:false,free:false},
  {id:'V3',price:198,coupon:20,local:false,bulky:false,free:false},
  {id:'V4',price:199,coupon:30,local:true,bulky:true,free:false}
]

export function evaluate(rule, suite=cases) {
  const rows=suite.map(c=>{
    const actual=c.price-(rule.deduct?c.coupon:0)>=rule.minimum &&
      (!rule.localOnly||c.local) && (!rule.smallOnly||!c.bulky)
    return {...c,actual,ok:c.free===actual}
  })
  return {rows,correct:rows.filter(x=>x.ok).length}
}

const axes={minimum:[79,89,99,109,119],deduct:[false,true],localOnly:[false,true],smallOnly:[false,true]}
export function improve(rule, strategy) {
  const baseline=evaluate(rule)
  let score=baseline.correct, best=null, probes=0
  const first=baseline.rows.find(r=>!r.ok)
  for(const [key,values] of Object.entries(axes)){
    for(const value of values) {
      if(rule[key]===value)continue
      const next={...rule,[key]:value}
      const test=evaluate(next)
      probes++
      if(strategy==='first' && first && test.rows.find(r=>r.id===first.id).ok) {
        return {key,value,next,probes}
      }
      if(test.correct>score){score=test.correct;best={key,value,next}}
    }
  }
  return best?{...best,probes}:null
}

// Goal evaluation happens after each turn. Hidden examples are never used
// to pick a repair and are scored only after stopping.
export function goalLoop({minimum,deduct,localOnly,smallOnly,strategy,rounds}) {
  let rule={minimum,deduct,localOnly,smallOnly}
  const history=[], visited=new Set()
  let stop='budget'
  for(let i=0;i<rounds;i++){
    const result=evaluate(rule)
    const attempt={rule,...result}
    history.push(attempt)
    if(result.correct===cases.length){stop='achieved';break}
    if(strategy==='off'){stop='disabled';break}
    if(i+1===rounds)break
    const edit=improve(rule,strategy)
    if(!edit){stop='stalled';break}
    visited.add(JSON.stringify(rule))
    if(visited.has(JSON.stringify(edit.next))){stop='cycle';break}
    attempt.edit=edit
    rule=edit.next
  }
  return {stop,history,validation:evaluate(rule,heldOut),rule}
}
