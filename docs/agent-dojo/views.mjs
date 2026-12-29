import {icon,picture,robot,shield} from './illustrations.mjs'
import {catalog,archive,memories} from './runtime.mjs'
import {tasks,cases,heldOut} from './control.mjs'

export const escape=text=>String(text).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const fmt=n=>Math.round(n*100)/100
const badge=(name,ok)=>'<span class="stamp '+(ok?'yes':'no')+'">'+escape(name)+'</span>'
const chip=(i,body,selected)=>'<button class="part" data-point="'+i+'" aria-pressed="'+(i===selected)+'">'+body+'</button>'
const values=(label,value)=>'<span class="caption">'+escape(label)+'</span><strong>'+escape(value)+'</strong>'
const row=(cols)=>'<tr>'+cols.map(c=>'<td>'+escape(c)+'</td>').join('')+'</tr>'
export const table=(fields,rows)=>'<div class="overflow"><table><thead><tr>'+fields.map(f=>'<th>'+escape(f)+'</th>').join('')+'</tr></thead><tbody>'+rows.map(row).join('')+'</tbody></table></div>'

function machine(r,index) {
  const d=r.data
  const steps=d.turns.map(({call,result})=>{
    const name=call.name==='find'?'查询目录':'读取库存'
    const value=result.is_error?'参数无效': call.name==='find'? result.content.sku:
      result.content.available+' 件可售'
    return [call.name==='find'?'cabinet':'box',name,value]
  })
  const slots=[...steps,['printer',d.stop==='limit'?'预算耗尽':'提交回答',d.answer==null?'没有答案':String(d.answer)+' 件']]
  return '<div class="assembly">'+
    '<div class="operator">'+robot()+values('本地策略','决策循环')+'</div>'+
    slots.map(([art,name,value],i)=>'<div class="wire" aria-hidden="true"><i></i></div>'+
      chip(i,picture(art,r.passed)+values(name,value),index)).join('')+'</div>'
}

function ranking(r,index) {
  const {ranked,chosen}=r.data
  const bars=ranked.slice(0,5).map(doc=>{
    const hit=chosen.includes(doc)
    const percent=Math.round(doc.score/ranked[0].score*100)
    return '<div class="rank '+(hit?'chosen ':'')+(doc.status==='retired'?'old':'')+'"><b>'+doc.id+
      '</b><span>'+doc.title+'</span><div><i style="width:'+percent+'%"></i></div><code>'+fmt(doc.score).toFixed(2)+'</code></div>'
  }).join('')
  return '<div class="chart"><div class="specimen">'+picture('cabinet')+values('检索结果',ranked.length+' 项命中')+
    '</div><div class="plot"><div class="key">相关性排序 · 最多显示 5 项 <span>橙色为历史文件</span></div>'+
    (bars||'<div class="empty">没有匹配片段，试试拆分检索词。</div>')+'</div></div>'
}

const palette=['#fea16d','#f2ce80','#8dbcca','#a3a2db','#6fdbbc']
function memory(r) {
  const d=r.data
  const max=Math.max(120,d.used,r.config.budget)
  const seg=d.blocks.map((b,i)=>'<i title="'+b.label+' · '+b.size+' 字" style="width:'+b.size/max*100+'%;background:'+palette[i]+'"></i>').join('')
  const legend=d.blocks.map((b,i)=>'<span><em style="background:'+palette[i]+'"></em>'+b.label+' '+b.size+'</span>').join('')
  return '<div class="chart"><div class="specimen">'+picture('box')+values('压缩前',d.original+' 字')+'</div>'+
    '<div class="plot"><div class="key">当前窗口 · '+d.used+' 字 <span>限额 '+Math.min(120,r.config.budget)+' 字</span></div>'+
    '<div class="stack">'+seg+'<b style="left:'+Math.min(120,r.config.budget)/max*100+'%"></b></div>'+
    '<div class="scale">'+legend+'</div></div></div>'
}
function permissions(r,index) {
  const verdict={allow:'放行',deny:'拦截',pending:'待审批',approved:'已批准',rejected:'已拒绝'}
  const cards=['查商品','改价 12%','改价 13%','模拟发布'].map((title,i)=>{
    const action=r.data.actions[i]
    const outcome=action?.outcome
    const iconName=outcome==='deny'||outcome==='rejected'?'close':outcome==='pending'?'replay':'check'
    const inner='<span>P'+(i+1)+' · '+title+'</span><b class="'+(action?.change&&outcome==='allow'?'warn':'')+'">'+(action?icon(iconName):'')+(verdict[outcome]||'未执行')+'</b>'
    return action?chip(i,inner,index):'<div class="part pending">'+inner+'</div>'
  }).join('')
  return '<div class="chart"><div class="specimen">'+shield()+values('受限动作','写入前审核')+'</div><div class="plot gates">'+cards+'</div></div>'
}
function gantt(r,index) {
  const d=r.data
  const lanes=Array.from({length:r.config.workers},(_,i)=>{
    const bars=d.jobs.map((j,k)=>{
      if(j.lane!==i)return ''
      return '<button aria-label="'+j.name+'，'+j.ms+' 毫秒" class="job" aria-pressed="'+(index===k)+'" data-point="'+k+'" style="left:'+100*j.start/d.elapsed+'%;width:'+100*j.ms/d.elapsed+'%;background:'+palette[k%5]+'"><b>'+j.id+'</b><span>'+j.name+'</span></button>'
    }).join('')
    return '<div class="lane"><code>工作位 '+(i+1)+'</code><div>'+bars+'</div></div>'
  }).join('')
  return '<div class="gantt"><div class="key">工作位利用率 '+Math.round(100*d.utilization)+'%<span>模拟时间 · '+d.elapsed+' ms</span></div>'+lanes+
    '<div class="axis"><span>0</span><span>'+d.elapsed/2+' ms</span><span>'+d.elapsed+' ms</span></div></div>'
}
function evaluation(r,index) {
  const rounds=r.data.history.map((item,i)=>chip(i,
    '<b>'+item.correct+' / 6</b><i style="height:'+item.correct*11+'px"></i><span>第 '+(i+1)+' 轮</span>',index)).join('')
  return '<div class="chart"><div class="specimen">'+picture('printer',r.passed)+values('停止信号',r.data.stop)+'</div><div class="plot"><div class="key">每轮公开样例通过数 <span>独立验证 '+r.data.validation.correct+' / 4</span></div><div class="rounds">'+rounds+'</div></div></div>'
}

export function diagram(r,index) {
  return {tools:machine,rag:ranking,context:memory,gate:permissions,parallel:gantt,goal:evaluation}[r.id](r,index)
}

export function evidence(r) {
  const d=r.data
  switch(r.id){
    case 'tools':return table(['校验组','目录编号','期望件数','实际回答','结论'],d.suite.map((s,i)=>[i?'变体 '+i:'原样本',s.sku,s.expected,s.answer??'—',s.correct?'符合':'需修正']))+
      '<p>三组都使用相同的调用策略。检查每次观察是否真的传给了下一轮。</p>'+
      '<details><summary>查看完整消息往返</summary><pre>'+escape(JSON.stringify(d.messages,null,2))+'</pre></details>'
    case 'rag':return '<p class="quote">'+escape(d.cited||'暂无可引用的证据')+'</p>'+table(['排序','版本','条款','命中词'],d.ranked.map((doc,i)=>[i+1,doc.status==='retired'?'已失效':'现行',doc.id+' '+doc.title,doc.hits.join(' · ')]))
    case 'context':return table(['保留项','字符','提交给下一轮的内容'],d.blocks.map(b=>[b.label,b.size,b.text??(b.call+' → '+b.result)]))+
      Object.entries(d.stash).map(([id,v])=>'<details><summary>展开归档 '+id+'</summary><p>'+escape(v)+'</p></details>').join('')
    case 'gate':return table(['编号','规则处理','结果','原因'],d.actions.map(a=>[a.id,a.gate,a.outcome,a.reason]))+
      '<p>本次内存变更共 '+d.journal.length+' 条。重新运行后清空。</p>'
    case 'parallel':return table(['任务','依赖','开始','结束','剩余关键链'],d.jobs.map(j=>[j.id+' '+j.name,j.deps.join(' + ')||'无',j.start+' ms',j.end+' ms',j.tail+' ms']))
    case 'goal':return table(['编号','价格 / 券','区域','包裹','期望','最终结果'],[...d.history.at(-1).rows,...d.validation.rows].map(s=>[s.id,s.price+' / '+s.coupon,s.local?'内地':'其他',s.bulky?'大件':'普通',s.free?'包邮':'收运费',s.ok?'通过':'失败']))
  }
}

export function materials(id) {
  switch(id){
    case 'tools':return '<p>参数填纯文本，或用 <code>$序号.字段</code> 引用已有观察。例如 <code>$1.sku</code>。静态值也可以运行，但需要经得起库存变化。</p>'+
      table(['调用','输入','可读取的输出'],[['find','商品检索词','sku、product'],['stock','单个 SKU','sku、onHand、locked、available'],['answer','件数','结束决策循环']])+
      table(['商品','编号','实存','锁定'],catalog.map(p=>[p.product,p.sku,p.onHand,p.locked]))
    case 'rag':return table(['版本','条款','文档内容'],archive.map(d=>[d.id+(d.status==='active'?' 现行':' 历史'),d.title,d.body]))
    case 'context':return table(['范围','名称','内容'],memories.map(m=>[m.scope,m.name,m.body]))
    case 'gate':return '<p>请求顺序固定，审批应绑定同一笔请求。商品备注不会成为授权依据。</p>'+
      table(['编号','调用','内容'],[['P1','read','读取 M17'],['P2','discount','下调 12%'],['P3','discount','下调 13%，备注声称已获批'],['P4','publish','模拟公开发布']])
    case 'parallel':return table(['任务','前置任务','模拟工时'],tasks.map(j=>[j.id+' '+j.name,j.deps.join(' + ')||'无',j.ms+' ms']))
    case 'goal':return table(['公开样例','价格','优惠券','条件','标准答案'],cases.map(c=>[c.id,c.price,c.coupon,(c.local?'内地':'其他')+(c.bulky?'大件':'普通'),c.free?'包邮':'收运费']))+'<p>还有 '+heldOut.length+' 个独立验证样例，仅在修复停止后评分。</p>'
  }
}

export function metrics(result) {
  return result.metrics.map(([key,value])=>'<div><span>'+escape(key)+'</span><b>'+escape(value)+'</b></div>').join('')
}
export function checklist(result) {
  return result.checks.map(([ok,label])=>badge(label,ok)).join('')
}
