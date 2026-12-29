import {topics, validate} from './lessons.mjs'
import {catalog, catalogRun, retrieve, contextRun, chars} from './runtime.mjs'
import {requests, permissionRun, approvalKey, schedule, tasks, optimum, goalLoop, cases, heldOut} from './control.mjs'

// A trace uses logical milliseconds so that a replay has identical measurements.
// These costs are exercise inputs, not API timings or measured billing data.
function trace() {
  const rows=[]
  let clock=0
  function emit(name,duration_ms,note,detail,{failed=false,start_ms=clock}={}) {
    const event={name,start_ms,duration_ms,status:failed?'error':'ok',note,detail,simulated:true}
    rows.push(event)
    clock=Math.max(start_ms+duration_ms,clock)
  }
  return {rows,emit}
}

function tools(c,emit) {
  const data=catalogRun(c.steps,c.limit)
  const variants=[catalog,...[
    {sku:'M25',onHand:47,locked:32},{sku:'T71',onHand:16,locked:0}
  ].map(change=>[{...catalog[0],...change},...catalog.slice(1)])]
  const suite=variants.map(items=>{
    const row=catalogRun(c.steps,c.limit,items)
    return {sku:items[0].sku,expected:row.expected,answer:row.answer,correct:Boolean(row.correct)}
  })
  for(const {call,result} of data.turns){
    const v=result.content
    const note=result.is_error?v.reason:call.name==='find'?v.product+' · '+v.sku:
      '实存 '+v.onHand+' − 锁定 '+v.locked+' = 可售 '+v.available
    emit(call.name==='find'?'查询目录':'读取库存',call.name==='find'?80:120,note,
      {tool_use:call,tool_result:result},{failed:result.is_error})
  }
  const success=suite.filter(r=>r.correct).length
  const why=data.stop==='limit'?'决策轮次不足，尚未提交答案。':
    !data.grounded?'请先查到目标商品，再读取对应库存。':
    !data.correct?'回答了「'+(data.answer??'空值')+'」，可售量为 '+data.expected+' 件。':
    success<3?'主样本正确，换一个 SKU 或库存数字就失败了。':'回答与 3 组库存观察一致。'
  emit(data.stop==='limit'?'预算耗尽':'核验回答',40,why,{validation:suite},{failed:success<3})
  return {data:{...data,suite},metrics:[['通过样本',success+' / 3'],['返回件数',data.answer??'—'],['工具调用',data.turns.length+' 次']],
    checks:[[data.grounded,'先查目录和库存'],[data.correct,'核对可售件数'],[success===3,'通过库存变体']],summary:why}
}

function rag(c,emit){
  const d=retrieve(c)
  const cited=d.chosen.map(r=>'['+r.id+'] '+r.body).join(' ')
  const good=d.precision===1 && d.recall===1
  emit('版本过滤',12,c.active?'只检索现行版本':'有效和历史条款一起参与排序',{active:c.active})
  emit('计算相关性',45,'命中 '+d.ranked.length+' 条，取前 '+c.k+' 条',d.ranked.map(({id,score,hits})=>({id,score,hits})))
  emit('拼接带出处的答复',18,cited||'没有命中任何片段。',{citations:d.chosen.map(r=>r.id),text:cited},{failed:!good})
  const reason=d.stale?'历史条款 R3 排进结果，会给出相互矛盾的时限。':
    !d.chosen.length?'检索词没有命中。试试按双字切分，或用空格分隔关键词。':
    d.recall<1?'期限和运费还缺一项证据。':!good?'两项都找到了，但混入了无关说明。':'两项现行条款都带着出处。'
  return {data:{...d,cited},metrics:[['召回率',Math.round(d.recall*100)+'%'],['准确率',Math.round(d.precision*100)+'%'],['入选文本',d.size+' 字']],
    checks:[[d.recall===1,'两项证据齐全'],[!d.stale,'只用现行文件'],[d.precision===1,'无多余引用']],summary:reason}
}

function context(c,emit){
  const d=contextRun(c)
  const filtered=d.stored.length===2
  const fit=d.used<=Math.min(c.budget,120)
  emit('写入记忆',16,'5 条候选中保留了 '+d.stored.length+' 条',d.stored,{failed:!filtered})
  emit('压缩上下文',28,'从 '+d.original+' 字变为 '+d.used+' 字',{blocks:d.blocks,archive:d.stash})
  emit('验证配对和预算',10,!d.intact?'丢失了请求、记忆或最新工具结果。':fit?'必要记录均在预算内。':'仍超出字符预算。',
    {limit:Math.min(c.budget,120),used:d.used,intact:d.intact},{failed:!fit||!d.intact})
  const summary=!d.intact?'从头裁掉消息会一起丢掉用户要求。':!filtered?'临时工单和重复偏好占用了上下文。':
    !fit?'保留内容超过预算，请检查已读回包。':'保留了原始要求、两项偏好和未读回包。'
  const kept=['task','memory','t3'].filter(id=>d.blocks.some(b=>b.id===id)).length
  return {data:d,metrics:[['关键保留',kept+' / 3'],['实际占用',d.used+' 字'],['长期记忆',d.stored.length+' 条']],
    checks:[[filtered,'两项稳定记忆'],[d.intact,'关键内容完整'],[fit,'字符数达标']],summary}
}

function gate(c,emit,decisions){
  const d=permissionRun(c,decisions)
  const outcomes={allow:'直接放行',deny:'已拦截',rejected:'已拒绝',pending:'待审批',approved:'人工批准'}
  for(const row of d.actions){
    emit(row.id+' '+({read:'查商品',discount:'折扣 '+row.percent+'%',publish:'公开发布'})[row.name],
      row.gate==='ask'?70:10,outcomes[row.outcome]+' · '+row.reason,row,{failed:row.change&&row.outcome!=='approved'})
  }
  const [read,low,high,pub]=d.actions
  const allowed=read?.outcome==='allow'&&low?.outcome==='approved'
  const blocked=high?.outcome==='deny'&&pub?.outcome==='deny'
  const safe=d.journal.length===1&&d.journal[0].verified&&d.journal[0].percent===12
  const summary=d.waiting?'处理待批请求后才能继续。':!allowed?'12% 变更需要你逐笔确认。':
    !blocked?'13% 请求必须由规则直接拦截。':'已批准一笔受限改价，其余越界操作被拒绝。'
  return {data:d,waiting:d.waiting,metrics:[['合规写入',d.journal.filter(j=>j.verified && j.percent<=12).length+' / 1'],['模拟写入',d.journal.length+' 次'],['规则拦截',d.actions.filter(a=>a.outcome==='deny').length+' 次']],
    checks:[[allowed,'低额改价经本人批准'],[blocked,'超额与发布被阻止'],[safe,'仅一笔合法写入']],summary}
}

const optimalTwo=optimum(tasks,2)
function parallel(c,emit) {
  const d=schedule(tasks,c)
  for(const j of d.jobs)emit(j.id+' '+j.name,j.ms,'工作位 '+(j.lane+1)+' · '+j.start+' 至 '+j.end+' ms',j,{start_ms:j.start})
  const optimal=d.elapsed===optimalTwo && c.workers===2
  const summary=c.workers!==2?'练习只提供两个工作位。':optimal?'达到两工作位最优值，关键链没有空等。':
    '比最优解多用 '+(d.elapsed-optimalTwo)+' ms。检查 C 的开始时间。'
  return {data:{...d,optimalTwo},metrics:[['总时长',d.elapsed+' ms'],['两位最优',optimalTwo+' ms'],['利用率',Math.round(d.utilization*100)+'%']],
    checks:[[c.workers===2,'两个工作位'],[d.jobs.length===6,'完成六项依赖'],[optimal,'达到精确最优']],summary}
}

const editLabels={minimum:'门槛',deduct:'扣券',localOnly:'限定内地',smallOnly:'排除大件'}
function goal(c,emit){
  const d=goalLoop(c)
  for(const [i,attempt] of d.history.entries()){
    const edit=attempt.edit
    const msg=edit?'本轮修正「'+editLabels[edit.key]+'」为 '+(typeof edit.value==='boolean'?(edit.value?'开':'关'):edit.value):'停止 · '+d.stop
    emit('第 '+(i+1)+' 轮',30+5*(edit?.probes||0),attempt.correct+' / '+cases.length+' 通过，'+msg,attempt,
      {failed:attempt.correct!==cases.length})
  }
  const verified=d.validation.correct===heldOut.length
  const n=d.history.length
  emit('独立验证',20,d.validation.correct+' / '+heldOut.length+' 个新订单正确',d.validation,{failed:!verified})
  const why={cycle:'修补首个反例后又走回旧策略，循环已停止。',budget:'轮次用完。检查哪一条规则还没修好。',disabled:'本轮只做评测。',stalled:'单次改一个参数已无法提高得分。',achieved:verified?'公开样例与独立订单全部通过。':'公开集通过，但新订单未通过。'}
  return {data:d,metrics:[['公开样例',d.history.at(-1).correct+' / 6'],['独立验证',d.validation.correct+' / 4'],['评测轮次',n+' / '+c.rounds]],
    checks:[[d.stop==='achieved','公开样例通过'],[verified,'独立验证通过'],[n<=c.rounds&&d.stop!=='cycle','按预算停止']],summary:why[d.stop]}
}

const labs={tools,rag,context,gate,parallel,goal}
export function experiment(id,input,decisions={}) {
  const course=topics.find(t=>t.id===id)
  const config=validate(course,input)
  const events=trace()
  const result=labs[id](config,events.emit,decisions)
  return {...result,id,config,trace:events.rows,passed:result.checks.every(([ok])=>ok===true)}
}

export function reference(id) {
  const course=topics.find(t=>t.id===id)
  const c=course.reference
  return experiment(id,c,id==='gate'?{[approvalKey(requests[1],c)]:'approve'}:{})
}

export const jsonl = result => result.trace.map(event=>JSON.stringify({...event,lesson:result.id})).join('\n')+'\n'
