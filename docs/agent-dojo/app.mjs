import { topics, upstream } from './lessons.mjs'
import { icon, logo } from './illustrations.mjs'
import { toolArgs } from './runtime.mjs'
import { experiment, reference, jsonl } from './engine.mjs'
import { remember, capture, archive, loadArchive, replay, format } from './records.mjs'
import { diagram, evidence, materials, metrics, checklist, escape, table } from './views.mjs'
import { retrievalBench, contextBench, dispatchBench, goalBench } from './bench.mjs'

const $=id=>document.getElementById(id)
const set=(id,text)=>$(id).textContent=text
const html=(id,markup)=>$(id).innerHTML=markup
const ordinal=i=>String(i+1).padStart(2,'0')
const copy=value=>JSON.parse(JSON.stringify(value))
const names={find:'查询目录',stock:'读取库存',answer:'提交回答'}
const reduced=matchMedia('(prefers-reduced-motion: reduce)')
const choose=(name,button)=>[...$(name).querySelectorAll('button')].forEach(b=>b.setAttribute('aria-pressed',String(b===button)))
const summaryText=record=>record.metrics.map(([key,value])=>key+' '+value).join(' · ')
const localKey='akuya.'+format
let records=[], index=0, course, params, result, selected=0, votes={}, dirty=false
let origin='初始样例'
const drafts=new Map()

html('logo',logo)
for(const elem of document.querySelectorAll('[data-icon]'))elem.insertAdjacentHTML('afterbegin',icon(elem.dataset.icon))
if(!/Mac|iPhone|iPad/.test(navigator.platform))$('run').querySelector('kbd').textContent='Ctrl ↵'
try{
  const bytes=localStorage.getItem(localKey)
  if(bytes)records=loadArchive(bytes)
}catch{set('storage-note','本机记录暂不可用，可手动导出课程')}

function persist(){
  try{localStorage.setItem(localKey,JSON.stringify(archive(records)))}
  catch{set('storage-note','本机无法保存，请导出课程记录')}
}
function download(file,body,mime){
  const a=document.createElement('a')
  const url=URL.createObjectURL(new Blob([body],{type:mime}))
  a.href=url
  a.download=file
  a.click()
  setTimeout(()=>URL.revokeObjectURL(url),1000)
}
function menu(){
  const passes=new Set(records.filter(r=>r.passed).map(r=>r.lesson))
  set('progress',passes.size+' / '+topics.length)
  $('meter').setAttribute('aria-valuenow',passes.size)
  html('meter',topics.map((t,i)=>'<i class="'+(passes.has(t.id)?'finished':i===index?'active':'')+'"></i>').join(''))
  html('lessons',topics.map((t,i)=>'<button data-lesson="'+t.id+'" aria-current="'+(i===index?'step':'false')+'">'+
    '<span class="ordinal">'+ordinal(i)+'</span>'+icon(t.id)+'<strong>'+t.title+'</strong>'+
    (passes.has(t.id)?'<span class="done" aria-label="已通过">'+icon('check')+'</span>':'')+'</button>').join(''))
  for(const button of $('lessons').children)button.onclick=()=>navigate(button.dataset.lesson)
  const active=$('lessons').children[index]
  if($('lessons').scrollWidth>$('lessons').clientWidth && (active.offsetLeft+active.offsetWidth>$('lessons').scrollLeft+$('lessons').clientWidth||active.offsetLeft<$('lessons').scrollLeft)){
    $('lessons').scrollLeft=active.offsetLeft-8
  }
}
function navigate(id){
  if(location.hash==='#'+id)load(id)
  else location.hash=id
}
function load(id,record){
  if(course)drafts.set(course.id,copy(params))
  index=Math.max(0,topics.findIndex(t=>t.id===id))
  course=topics[index]
  const previous=record??records.findLast(r=>r.lesson===course.id)
  params=copy(record?.params??drafts.get(course.id)??previous?.params??course.starter)
  result=previous?replay(previous):experiment(course.id,course.starter)
  origin=previous?'复盘记录':'样例运行'
  selected=result.trace.length-1
  dirty=Object.keys(result.config).some(k=>JSON.stringify(params[k])!==JSON.stringify(result.config[k]))
  votes={}
  set('breadcrumb','LAB '+ordinal(index)+'  /  '+course.code)
  set('title',course.heading)
  set('brief',course.brief)
  set('mission',course.mission)
  set('notes',course.notes)
  set('map-text',course.mapping)
  $('chapter').href=upstream+course.chapter+'/code.py'
  set('chapter','查看 '+course.chapter+' 源码 ↗')
  set('hint-text',course.hint)
  $('hint-text').hidden=true
  $('hint').setAttribute('aria-expanded','false')
  $('error').hidden=true
  $('principle').open=false
  $('bench').open=false
  $('bench').hidden=['tools','gate'].includes(course.id)
  $('bench-data').replaceChildren()
  menu()
  edit()
  render()
  window.scrollTo({top:0})
}
function edit(){
  const fields=course.fields.map(([key,label,type,values,max,unit])=>{
    let body=''
    if(type==='select')body='<select id="f-'+key+'">'+values.map(([value,title])=>
      '<option '+(value===params[key]?'selected':'')+' value="'+value+'">'+title+'</option>').join('')+'</select>'
    if(type==='range')body='<div class="range"><input type="range" min="'+values+'" max="'+max+'" value="'+params[key]+'" id="f-'+key+'">'+
      '<output id="v-'+key+'">'+params[key]+unit+'</output></div>'
    if(type==='text')body='<input id="f-'+key+'" type="text" maxlength="100" spellcheck="false" value="'+escape(params[key])+'">'
    if(type==='toggle')body='<input type="checkbox" id="f-'+key+'" '+(params[key]?'checked':'')+'>'
    return '<label class="field '+type+'" data-key="'+key+'" for="f-'+key+'"><span>'+label+'</span>'+body+'</label>'
  })
  let extra=''
  if(course.id==='tools'){
    extra='<div class="labels"><span>动作</span><span>参数值</span></div>'+
      params.steps.map((s,i)=>'<div class="call"><em>'+ordinal(i)+'</em><select aria-label="第 '+(i+1)+' 步工具" id="tool-'+i+'">'+
        Object.entries(names).map(([op,name])=>'<option value="'+op+'" '+(op===s.tool?'selected':'')+'>'+name+'</option>').join('')+
        '</select><div class="argument"><label for="arg-'+i+'" id="arg-label-'+i+'">'+toolArgs[s.tool]+'</label>'+
        '<input type="text" maxlength="70" spellcheck="false" id="arg-'+i+'" value="'+escape(s.arg)+'"></div></div>').join('')
  }
  html('settings',extra+fields.join(''))
  if(course.id==='tools'){
    for(const [i,step] of params.steps.entries()){
      $('tool-'+i).onchange=e=>{
        step.tool=e.target.value
        set('arg-label-'+i,toolArgs[step.tool])
        changed()
      }
      $('arg-'+i).oninput=e=>{step.arg=e.target.value;changed()}
    }
  }
  for (const [key,,type,values,,unit] of course.fields){
    const field=$('f-'+key)
    function change(){
      params[key]=type==='toggle'?field.checked:type==='range'||(type==='select'&&typeof values[0][0]==='number')?Number(field.value):field.value
      if(type==='range')set('v-'+key,params[key]+unit)
      if(key==='policy')toggleOrder()
      changed()
    }
    if(type==='select'||type==='toggle')field.onchange=change
    else field.oninput=change
  }
  toggleOrder()
}
function toggleOrder(){
  if(course.id==='parallel')document.querySelector('[data-key=order]').hidden=params.policy!=='custom'
}
function changed(){
  votes={}
  dirty=true
  $('error').hidden=true
  $('approval').hidden=true
  $('advance').hidden=true
  set('origin','参数已改 · 待运行')
  $('result').className='result draft'
  set('verdict','请运行新策略')
  set('summary','图和轨迹仍显示上一次结果。')
  $('checks').hidden=true
}
function run(continuation=false) {
  if(!continuation)votes={}
  let candidate
  try{candidate=experiment(course.id,params,votes)}
  catch(err){
    set('error',err.message)
    $('error').hidden=false
    return
  }
  result=candidate
  origin='本次运行'
  dirty=false
  $('error').hidden=true
  selected=result.trace.length-1
  if(!result.waiting){
    records=remember(records,capture(result,votes))
    persist()
    menu()
  }
  render()
  if(result.waiting||matchMedia('(max-width:760px)').matches){
    $('result').scrollIntoView({behavior:reduced.matches?'instant':'smooth',block:'nearest'})
  }
}
function selectPoint(i){
  if(i<0||i>=result.trace.length)return
  selected=i
  const list=$('trace-list')
  choose('trace-list',list.children[i])
  for(const b of $('diagram').querySelectorAll('[data-point]'))b.setAttribute('aria-pressed',Number(b.dataset.point)===selected)
  for(const b of list.children)b.tabIndex=Number(b.dataset.event)===selected?0:-1
  $('prev').disabled=i===0
  $('next').disabled=i===result.trace.length-1
  const item=result.trace[i]
  set('time','第 '+(i+1)+' / '+result.trace.length+' 步 · '+item.start_ms+'–'+(item.start_ms+item.duration_ms)+' ms')
  const action=list.children[i]
  if(action.offsetTop<list.scrollTop)list.scrollTop=action.offsetTop
  if(action.offsetTop+action.offsetHeight>list.scrollTop+list.clientHeight)list.scrollTop=action.offsetTop+action.offsetHeight-list.clientHeight
  set('stage-label',item.name+'  /  '+item.duration_ms+' ms')
}

function render(){
  set('origin',origin+' · 模拟时钟')
  html('diagram',diagram(result,selected))
  for(const b of $('diagram').querySelectorAll('[data-point]'))b.onclick=()=>selectPoint(Number(b.dataset.point))
  html('metrics',metrics(result))
  html('trace-list',result.trace.map((e,i)=>'<button data-event="'+i+'" class="'+e.status+'"><span class="dot"></span>'+
    '<strong>'+escape(e.name)+'</strong><span class="note">'+escape(e.note)+'</span><code>'+e.duration_ms+' ms</code></button>').join(''))
  for(const b of $('trace-list').children){
    b.onclick=()=>selectPoint(Number(b.dataset.event))
    b.onkeydown=e=>{
      if(['ArrowUp','ArrowDown'].includes(e.key)){
        e.preventDefault()
        selectPoint(selected+(e.key==='ArrowUp'?-1:1))
        $('trace-list').children[selected].focus({preventScroll:true})
      }
    }
  }
  selectPoint(selected)
  $('checks').hidden=false
  html('checks',checklist(result))
  $('result').className='result '+(result.waiting?'pending':result.passed?'pass':'fail')
  set('verdict',result.waiting?'等待你的审批':result.passed?'实验通过':'等待修正')
  set('summary',result.summary)
  $('advance').hidden=!result.passed
  set('advance',index===topics.length-1?'查看复盘':'下一关 →')
  html('evidence',evidence(result))
  $('approval').hidden=!result.waiting
  if(result.waiting){
    const request=result.waiting
    html('approval','<div><b>模拟折扣 · '+request.sku+' 下调 '+request.percent+'%</b><p>仅对本次练习有效，不会发布到店铺。</p></div>'+
      '<div class="row"><button id="reject">拒绝</button><button class="primary" id="approve">批准这笔模拟改价</button></div>')
    for(const action of ['approve','reject'])$(action).onclick=()=>{votes[request.key]=action;run(true)}
  }
  if(dirty)changed()
}

function show(title,markup){
  set('modal-title',title)
  html('body',markup)
  if(!$('modal').open)$('modal').showModal()
  $('body').scrollTop=0
}
function detail(){
  const entry=result.trace[selected]
  show('步骤 '+(selected+1)+' · '+entry.name,'<p>'+escape(entry.note)+'</p><pre>'+escape(JSON.stringify(entry.detail,null,2))+
    '</pre><p class="muted">时间由实验成本模型计算。轨迹可导出为 JSONL，供 Trace Lens 离线分析。</p>')
}
$('bench').ontoggle=()=>{
  if(!$('bench').open)return
  let content=''
  if(course.id==='rag'){
    const [word,bm]=retrievalBench()
    content='<p>固定五条现行文档。对同一个海外退货需求换十种问法，要求两项证据都进入前两名。整词命中 '+word.solved+' 题，双字 BM25 命中 '+bm.solved+' 题。试试第六句，观察漏掉地区造成的误排。</p>'+
      table(['查询','整词匹配','双字 BM25'],word.trials.map((trial,i)=>[trial.query,trial.results.join(' · ')||'无',bm.trials[i].results.join(' · ')||'无']))
  }
  if(course.id==='context'){
    const labels={all:'全部保留',cut:'从头丢弃',archive:'归档已读'}
    content='<p>统一过滤记忆，保留最近已读设为 0，用 120 字预算比较压缩方式。</p>'+
      table(['方法','占用字符','保留目标与最新结果','未超预算'],contextBench().map(d=>[labels[d.method],d.used,d.intact?'是':'否',d.within?'是':'否']))
  }
  if(course.id==='parallel'){
    const {optimal,distribution}=dispatchBench()
    content='<p>用两个工作位，枚举六项任务的全部 720 种优先序。独立状态搜索允许主动等待，得到全局最优 '+optimal+' ms。</p>'+
      table(['完成时间','对应优先序','占比'],Object.entries(distribution).map(([ms,n])=>[ms+' ms',n,(n/720*100).toFixed(1)+'%']))
  }
  if(course.id==='goal'){
    const labels={off:'只测不改',first:'只修首错',best:'全量评测'}
    content='<p>固定初始门槛 79 元，三个附加条件全关，每次最多五轮。比较修复方式对新订单的影响。</p>'+
      table(['方法','轮次','公开通过','独立通过','原因'],goalBench().map(r=>[labels[r.strategy],r.rounds,r.public+' / 6',r.validation+' / 4',r.stop]))
  }
  html('bench-data',content)
}
function fullReview(){
  const statuses=topics.map(t=>{
    const runs=records.filter(r=>r.lesson===t.id)
    return [t.title,runs.length,runs.some(r=>r.passed)?'已通过':runs.length?'练习中':'未开始']
  })
  show('课程复盘',table(['实验','保存次数','阶段'],statuses)+
    '<p class="muted">每关最多留 8 次显式运行，并保留一次通过记录。预览与待批请求不记入成绩。</p>'+
    '<div class="row"><button id="restore">'+icon('upload')+'恢复课程</button><button id="save-all">'+icon('export')+'导出课程</button></div>'+
    '<p id="archive-error" role="alert"></p><h3>最近的实验</h3>'+
    (!records.length?'<p>运行一次实验，这里就会记录策略和结果。</p>':'')+
    records.map((record,i)=>'<button class="history" data-review="'+i+'"><strong>'+
      topics.find(t=>t.id===record.lesson).title+' · '+(record.passed?'通过':'待调整')+'</strong><span>'+
      escape(summaryText(record))+'</span>'+icon('arrow')+'</button>').reverse().join(''))
  for(const b of $('body').querySelectorAll('[data-review]'))b.onclick=()=>{
    const record=records[b.dataset.review]
    $('modal').close()
    history.replaceState(null,'','#'+record.lesson)
    load(record.lesson,record)
    set('origin','复盘记录 · 模拟时钟')
  }
  $('restore').onclick=()=>$('file').click()
  $('save-all').onclick=save
}
function save(){
  download('agent-dojo.json',JSON.stringify(archive(records),null,2),'application/json')
}
function compare(){
  const theAnswer=reference(course.id)
  const label=dirty?'上次运行':'当前结果'
  const method=course.id==='gate'?'<p>参考实验使用预先设置的模拟审批人。载入参数后仍需你亲自处理请求。</p>':''
  show('与参考策略对照',table(['指标',label,'参考结果'],result.metrics.map(([k,v],i)=>[k,v,theAnswer.metrics[i][1]]))+
    '<p>'+escape(course.hint)+'</p><h3>参考参数</h3><pre>'+escape(JSON.stringify(theAnswer.config,null,2))+'</pre>'+method+
    '<p>'+escape(course.notes)+'</p><button class="primary" id="apply">载入参考参数</button>')
  $('apply').onclick=()=>{
    $('modal').close()
    fill(course.reference)
  }
}
function fill(input){
  params=copy(input)
  edit()
  changed()
}
$('run').onclick=()=>run()
$('reset').onclick=()=>fill(course.starter)
$('mistake').onclick=()=>{fill(course.fault);run()}
$('hint').onclick=()=>{
  $('hint-text').hidden=!$('hint-text').hidden
  $('hint').setAttribute('aria-expanded',!$('hint-text').hidden)
}
$('compare').onclick=compare
$('materials').onclick=()=>show('实验材料 · '+course.title,'<p>'+escape(course.mission)+'</p>'+materials(course.id))
$('trace').onclick=()=>download('dojo-'+course.id+'.jsonl',jsonl(result),'application/x-ndjson')
$('save').onclick=save
$('review').onclick=fullReview
$('file').onchange=async e=>{
  const file=e.target.files[0]
  if(!file)return
  e.target.value=''
  try{
    if(file.size>300000)throw Error('文件过大')
    const restored=loadArchive(await file.text())
    if(!restored.length)throw Error('这份课程记录为空。')
    show('确认恢复课程','<p>已复算 '+restored.length+' 次实验。恢复会替换本机当前保存的 '+records.length+' 次实验记录。</p><div class="row"><button id="backup">先导出当前记录</button><button id="confirm" class="primary">替换并恢复</button></div>')
    $('backup').onclick=save
    $('confirm').onclick=()=>{
      records=restored
      drafts.clear()
      course=null
      persist()
      load(location.hash.slice(1))
      fullReview()
    }
  }catch{show('无法恢复','<p>请检查文件是否为本版导出的非空课程 JSON，以及其中的实验结果能否复算。</p>')}
}
$('advance').onclick=()=>index===topics.length-1?fullReview():navigate(topics[index+1].id)
$('detail').onclick=detail
$('prev').onclick=()=>selectPoint(selected-1)
$('next').onclick=()=>selectPoint(selected+1)
$('close').onclick=()=>$('modal').close()
window.addEventListener('keydown',e=>{
  if(e.key==='Enter'&&(e.metaKey||e.ctrlKey)&&!e.repeat&&!$('modal').open){e.preventDefault();run()}
})
window.addEventListener('hashchange',()=>load(location.hash.slice(1)))
load(location.hash.slice(1))
