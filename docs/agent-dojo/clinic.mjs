import {models, tools, cases} from './route-data.mjs'
import {logo, robot} from './illustrations.mjs'

export const hits = item => item.picks.filter(p=>p.predicted===item.expected).length
const modes = {all:'全部题目', split:'模型分歧', zero:'模型全错', fixed:'规则改对', missed:'初次错题'}
const names = Object.keys(tools)
// Teaching notes about question wording, not model-generated explanations.
const clues = new Map([
  ['列出销售额最高的五个商品。','销售额是排序依据，“五个商品”决定了要按商品分组。'],
  ['把昨天的客户地址发给我。','公开账本没有客户地址，交易日期无法补足这个字段。'],
  ['上周有什么适合组合展示的商品？','先检查哪些商品经常出现在同一单里。共购关系还需要展示试验验证。'],
  ['哪个销售地区的净额下滑得最多？','“下滑”描述变化，“哪个销售地区”才决定分组。要先按市场比较，再看降幅。'],
  ['请查一查今天的天气。','账本里有日期，却没有天气观测。'],
  ['是不是有一张特别大的订单撑起了本周业绩？','试着剔除最大一张销售单，看本周净额还剩多少。这是在检查大单依赖。'],
  ['这周卖出去件数最少的五款产品是哪些？','“件数最少”需要按销量升序排商品。在交易明细里找不到从未售出的全量商品。']
])
const num = i => String(i+1).padStart(2,'0')
const esc = val => String(val).replace(/[&<>"']/g,ch=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]))

export function indices(mode, attempts) {
  return cases.flatMap((item,i)=>{
    const include = mode==='all' ||
      (mode==='split' && new Set(item.picks.map(p=>p.predicted)).size>1) ||
      (mode==='zero' && hits(item)===0) ||
      (mode==='fixed' && item.before!==item.expected && item.after===item.expected) ||
      (mode==='missed' && attempts.has(i) && attempts.get(i).first!==item.expected)
    return include?[i]:[]
  })
}

export function record(previous,pick,guess) {
  return {first:previous?.first??pick,pick,guess}
}

export function statistics() {
  const count = fn=>cases.filter(fn).length
  const all = models.map(({label,quant},i)=>{
    const times = cases.map(c=>c.picks[i].ms).sort((a,b)=>a-b)
    const mid=Math.floor(times.length/2)
    const median=times.length%2 ? times[mid] : (times[mid-1]+times[mid])/2
    return {label,quant,median,correct:count(c=>c.picks[i].predicted===c.expected)}
  })
  return [...all,...['before','after'].map(key=>({
    label:key==='before'?'修复前规则':'修复后规则', correct:count(item=>item[key]===item.expected)
  }))]
}

function start(){
  const $=id=>document.getElementById(id)
  const attempts=new Map()
  let active=cases.findIndex(item=>hits(item)===0), mode='all', pool
  if(active<0)active=0
  $('logo').innerHTML=logo
  $('mascot').innerHTML=robot()
  $('progress-bar').max=cases.length
  $('totals').innerHTML=statistics().map(r=>
    '<div class="system"><div class="row"><b>'+esc(r.label)+'</b><span>'+(r.quant?esc(r.quant)+' · '+Number(r.median.toFixed(1))+' ms':'无模型')+'</span></div>'+
    '<div class="row"><progress max="'+cases.length+'" value="'+r.correct+'" aria-label="'+esc(r.label)+' 命中题数"></progress>'+
    '<code>'+r.correct+'/'+cases.length+'</code></div></div>').join('')
  $('options').innerHTML=names.map((name,n)=>
    '<label><input type="radio" value="'+n+'" name="tool"><span class="tool"><b><kbd>'+(n+1)%10+'</kbd>'+esc(name)+'</b><span>'+esc(tools[name])+'</span></span></label>'
  ).join('')

  function sidebar(){
    pool=indices(mode,attempts)
    $('filter').innerHTML=Object.entries(modes).map(([id,name])=>{
      const count=indices(id,attempts).length
      return '<option value="'+id+'" '+(id===mode?'selected ':'')+(count?'':'disabled')+'>'+name+' · '+count+'</option>'
    }).join('')
    $('numbers').innerHTML=pool.map(i=>{
      const a=attempts.get(i)
      const state=!a?'':a.first===cases[i].expected?'right':'wrong'
      const tag=!a?'未答':state==='right'?'首次命中':a.pick===cases[i].expected?'已改对':'首次选错'
      return '<button class="'+state+'" data-index="'+i+'" aria-current="'+(active===i?'step':'false')+
        '" aria-label="第 '+(i+1)+' 题，'+tag+'">'+num(i)+'</button>'
    }).join('')
    const right=[...attempts].filter(([i,a])=>a.first===cases[i].expected).length
    $('personal').textContent=right+' / '+attempts.size
    $('completion').textContent='已练 '+attempts.size+' / '+cases.length+' 题'
    $('progress-bar').value=attempts.size
  }

  function question(i,redo=false,focus=true){
    active=i
    sidebar()
    $('serial').textContent='CASE '+num(i)+' / '+cases.length+(redo?'　重新作答':'')
    $('question').textContent=cases[i].query
    $('answer').reset()
    $('submit').disabled=true
    $('blind').hidden=false
    $('revealed').hidden=true
    if(focus)$('challenge').focus()
    if(attempts.has(i)&&!redo) reveal(false)
  }

  function reveal(focus=true){
    const c=cases[active], a=attempts.get(active)
    const passed=a.pick===c.expected
    const correct=hits(c)
    const byTool=new Map()
    for(const p of c.picks)if(p.predicted!==c.expected)byTool.set(p.predicted,(byTool.get(p.predicted)??0)+1)
    const confused=[...byTool].sort((a,b)=>b[1]-a[1])[0]
    const guess=a.guess==null?'':a.guess===correct?' 你猜中了模型命中数。':' 你猜的是 '+a.guess+' 个。'
    const fact=correct===0?'四个模型都选错了。':'四个模型中有 '+correct+' 个命中。'
    const targetUse='「'+c.expected+'」'+tools[c.expected]
    const yourUse=passed?'':'「'+a.pick+'」'+tools[a.pick]+'　'
    const explain=confused?'其中 '+confused[1]+' 个选了「'+confused[0]+'」。'+(tools[confused[0]]??''):''
    const rule=c.before===c.after?'两版规则选择相同。':c.before!==c.expected&&c.after===c.expected?
      '这题是规则修复后改对的案例。':'两版规则的选择发生了变化。'
    $('feedback').className=passed?'hit':'miss'
    $('feedback').innerHTML='<h2>'+esc(passed?(a.first===a.pick?'选对了':'这次改对了')+' · '+a.pick:'你选了「'+a.pick+'」，标注为「'+c.expected+'」')+'</h2>'+
      '<p>'+esc(clues.get(c.query)||yourUse+targetUse)+'</p><p>'+esc(fact+guess+' '+explain)+'</p>'
    function line(label, predicted, detail){
      const ok=predicted===c.expected
      return '<div class="outcome"><b>'+esc(label)+'</b><span class="'+(ok?'hit':'miss')+'">'+(ok?'✓ ':'× ')+esc(predicted)+'</span><small>'+esc(detail)+'</small></div>'
    }
    $('outcomes').innerHTML='<h3>原始模型选择</h3>'+c.picks.map((p,i)=>
      line(models[i].label+' · '+models[i].quant,p.predicted,p.ms+' ms · '+p.tokens+' tokens')).join('')+
      '<h3>无模型规则</h3>'+line('修复前',c.before,'规则判断')+line('修复后',c.after,'规则判断')+'<p class="minor">'+rule+'</p>'
    $('blind').hidden=true
    $('revealed').hidden=false
    const next=[...pool.filter(i=>i>active),...pool.filter(i=>i<active)]
    const unseen=next.find(i=>!attempts.has(i))
    const wrong=indices('missed',attempts).filter(i=>attempts.get(i).pick!==cases[i].expected)
    const target=unseen??(mode==='missed'?next.find(i=>wrong.includes(i)):undefined)
    const other=cases.findIndex((_,i)=>!attempts.has(i))
    $('next').textContent=target!=null?'下一题 →':mode!=='missed'&&wrong.length?'再练错题 →':other>=0?'回到未答题 →':'从头复盘 →'
    $('next').onclick=()=>{
      if(target!=null)return question(target,mode==='missed')
      if(mode!=='missed'&&wrong.length){mode='missed';return question(wrong[0],true)}
      mode='all'
      question(other>=0?other:0,true)
    }
    if(focus)$('feedback').focus()
  }

  $('filter').onchange=e=>{
    mode=e.target.value
    question(indices(mode,attempts)[0],mode==='missed')
  }
  $('numbers').onclick=e=>{
    const b=e.target.closest('button')
    if(b)question(+b.dataset.index,mode==='missed')
  }
  $('options').onchange=()=>{$('submit').disabled=false}
  $('answer').onsubmit=e=>{
    e.preventDefault()
    const choice=$('answer').elements.tool.value
    if(!choice)return
    const guess=$('guess').value
    attempts.set(active,record(attempts.get(active),names[+choice],guess===''?null:+guess))
    sidebar()
    reveal()
  }
  $('retry').onclick=()=>question(active,true)
  document.addEventListener('keydown',e=>{
    if(e.ctrlKey||e.metaKey||e.altKey||e.repeat||e.target.tagName==='SELECT'||$('blind').hidden)return
    if(e.key==='Enter'&&e.target.name==='tool'&&!$('submit').disabled){
      e.preventDefault()
      $('answer').requestSubmit()
      return
    }
    if(!/^[0-9]$/.test(e.key))return
    const radio=$('options').querySelectorAll('input')[(+e.key+9)%10]
    if(radio){e.preventDefault();radio.click();radio.focus()}
  })
  question(active,false,false)
}

if(typeof document!=='undefined')start()
