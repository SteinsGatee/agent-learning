import React,{useEffect,useState} from 'react'
import {AlertTriangle,CalendarClock,CalendarDays,CalendarPlus,Check,ChevronRight,Clock3,Download,FileUp,LockKeyhole,
  Pencil,Plus,RefreshCw,Sparkles,Trash2,UnlockKeyhole,X} from 'lucide-react'
import {useDesk,api,blankTask,id,initialPlan,Icon,Modal,Empty,Notice,Options,minutesText,priority,shift,dayName,simpleDate,dateTime,addMinutes,download} from './common.jsx'

const periods={any:'随时',am:'上午',pm:'下午',evening:'晚上'}
const isMac=item=>item.id?.startsWith('mac-')
const startOf=day=>day+'T00:00'
const overlaps=(a,b)=>a.start<b.end&&a.end>b.start
const inWindow=(entry,start,days)=>overlaps(entry,{start:startOf(start),end:startOf(shift(start,days))})
const sameSlot=(a,b)=>a.start===b.start&&a.end===b.end
const span=item=>dateTime(item.start)+' – '+(item.start.slice(0,10)===item.end.slice(0,10)?item.end.slice(11,16):dateTime(item.end))
const asBusy=item=>isMac(item)?'日历占用':item.title
const asNumber=v=>v===''?'':Number(v)
const byStart=(a,b)=>a.start.localeCompare(b.start)
const replace=(entries,item)=>entries.some(e=>e.id===item.id)?entries.map(e=>e.id===item.id?item:e):[...entries,item]

export async function parseBatch(w,settings){
  const parsed=await api('parse',{text:w.input,anchor:w.anchor,settings})
  const tasks=parsed.tasks.map(t=>({...blankTask(),...t,id:t.id||id()}))
  const busy=parsed.busy.map(b=>({...b,id:b.id||id()}))
  if(!tasks.length&&!busy.length)return {...w,warnings:parsed.warnings.length?parsed.warnings:['暂时没识别出安排，请补充事项与时长。']}
  return {...w,input:'',dirty:true,preview:null,tasks:[...w.tasks,...tasks],busy:[...w.busy,...busy],
    warnings:parsed.warnings,added:tasks.length+busy.length}
}

function combined(s,w){
  const tasks=new Map(w.tasks.map(t=>[t.id,t]))
  const kept=s.blocks.filter(b=>tasks.has(b.task)&&(
    !inWindow(b,w.anchor,w.days)||b.end<=s.now||tasks.get(b.task).done))
  const fresh=w.preview.blocks.filter(b=>!kept.some(k=>k.task===b.task&&sameSlot(k,b)))
  return [...kept,...fresh].sort(byStart)
}

export function Agenda({day,home=false,lock}){
  const {state:s,work:w,overlayFor,complete}=useDesk()
  const tasks=home?s.tasks:w.tasks
  const busy=home?s.busy:w.busy
  const blocks=!home&&w.preview?combined(s,w):s.blocks
  const rows=blocks.filter(b=>inWindow(b,day,1)).map(b=>({...b,item:tasks.find(t=>t.id===b.task)})).filter(b=>b.item)
  const fixed=busy.filter(b=>inWindow(b,day,1))
  const entries=[...rows,...fixed].sort(byStart)
  if(!entries.length)return home?<div className="free-day">
    <Clock3/><h3>这一天还没有排定的事项</h3>
    <p>从手边的笔记选一篇，给自己留一段专注时间。</p>
  </div>:<p className="quiet">这一天没有安排。</p>
  return <ol className="timeline">{entries.map((b,i)=>{
    const task=b.item
    const fixedTime=task?.locked.some(x=>sameSlot(x,b))
    const done=task?.done, past=b.end<=s.now
    const clash=task&&fixed.some(m=>overlaps(m,b))
    const dayStart=day===b.start.slice(0,10)?b.start.slice(11,16):'00:00'
    const dayEnd=day===b.end.slice(0,10)?b.end.slice(11,16):'24:00'
    const editable=task||!isMac(b)
    const content=<><b>{task?task.title:asBusy(b)}</b><small>
      {task?(done?'已完成':fixedTime?'锁定任务':'专注时间'):isMac(b)?'Mac 日历 · 只读':'固定忙碌'}
      {clash&&<span className="overlap">与忙碌冲突</span>}
    </small></>
    return <li key={i} className={(done?'done ':past?'past ':'')+(!task?'reserved':'')}>
      <time>{dayStart}<small>{dayEnd}</small></time><i className="point"/>
      {editable?<button className="item-title" onClick={()=>overlayFor(task?
        {kind:'task',item:w.tasks.find(t=>t.id===task.id)||task}:{kind:'busy',item:b})}>{content}</button>
        :<div className="item-title">{content}</div>}
      {task&&home&&<Icon label={(done?'恢复 ':'完成 ')+task.title} onClick={()=>complete(task)}><span className={'tick'+(done?' checked':'')}>{done&&<Check size={14}/>}</span></Icon>}
      {task&&lock&&!done&&!past&&<Icon label={(fixedTime?'解除锁定 ':'锁定 ')+task.title} onClick={()=>lock(task,b,fixedTime)}>
        {fixedTime?<LockKeyhole size={16}/>:<UnlockKeyhole size={16}/>}
      </Icon>}
    </li>
  })}</ol>
}

export function Appointment(){
  const {overlay,close,work:w,stage,navigate,notify,read}=useDesk()
  const task=overlay.kind==='task', date=overlay.date||w.anchor
  const key=task?'tasks':'busy'
  const [item,set]=useState(()=>overlay.item||(task?{...blankTask(),...overlay.seed}:
    {id:id(),title:'',start:date+'T10:00',end:date+'T11:00'}))
  const [error,warn]=useState('')
  const others=w.tasks.filter(t=>t.id!==item.id)
  function field(k,v){set(prev=>({...prev,[k]:v}));warn('')}
  function updateLock(i,k,v){
    field('locked',item.locked.map((b,n)=>n===i?{...b,[k]:v}:b))
  }
  function finish(patch){
    stage(patch)
    navigate('plan')
    notify('已放进计划草案，预排并确认后生效')
  }
  function submit(e){
    e.preventDefault()
    if(!item.title.trim()){warn('请填写标题。');return}
    if(task){
      if(item.earliest&&item.due&&item.earliest>=item.due){warn('截止时间应晚于最早开始时间。');return}
      if(item.split&&item.chunk>item.minutes){warn('最小分段不能超过任务时长。');return}
      if(item.locked.some(slot=>slot.end<=slot.start)){warn('每个锁定时段的结束时间都要晚于起点。');return}
    }else if(item.end<=item.start){warn('结束时间要晚于开始时间。');return}
    const next={...item,title:item.title.trim()}
    if(task&&!next.split)next.chunk=Math.min(next.minutes,15)
    finish({[key]:replace(w[key],next)})
  }
  function remove(){
    if(!window.confirm('从草案移除「'+item.title+'」？'+(task?'确认计划后也会删除关联时段和其他任务对它的依赖。':'')))return
    if(task)finish({tasks:others.map(t=>({...t,depends:t.depends.filter(d=>d!==item.id)}))})
    else finish({busy:w.busy.filter(b=>b.id!==item.id)})
  }
  return <Modal title={(overlay.item?'编辑':'新增')+(task?'任务':'忙碌时段')}>
    <form className="editor" onSubmit={submit}>
      <label>{task?'任务名称':'忙碌事项'}<input autoFocus required value={item.title} placeholder={task?'给这件事起个名字':'例如 设计评审'} onChange={e=>field('title',e.target.value)}/></label>
      {task?<><div className="two">
        <label>时长（分钟）<input type="number" value={item.minutes} required min="1" onChange={e=>field('minutes',asNumber(e.target.value))}/></label>
        <label>优先级<select value={item.priority} onChange={e=>field('priority',Number(e.target.value))}>
          {[3,2,1].map(n=><option key={n} value={n}>{priority[n]}</option>)}
        </select></label>
        <label>最早开始<input type="datetime-local" value={item.earliest} onChange={e=>field('earliest',e.target.value)}/></label>
        <label>截止时间<input type="datetime-local" value={item.due} onChange={e=>field('due',e.target.value)}/></label>
        <label>时段偏好<select value={item.period} onChange={e=>field('period',e.target.value)}><Options items={periods}/></select></label>
        <label className="check"><input type="checkbox" checked={item.split} onChange={e=>field('split',e.target.checked)}/>允许拆分</label>
      </div>
      {item.split&&<label>每段最短（分钟）<input type="number" required min="1" max={item.minutes} value={item.chunk} onChange={e=>field('chunk',asNumber(e.target.value))}/></label>}
      <details className="fold"><summary>前置任务 · 已选 {item.depends.length} 项</summary>
        {!others.length&&<p>添加其他任务后可以设置依赖。</p>}
        {others.map(t=><label key={t.id} className="check"><input type="checkbox" checked={item.depends.includes(t.id)}
          onChange={e=>field('depends',e.target.checked?[...item.depends,t.id]:item.depends.filter(d=>d!==t.id))}/>{t.title}{t.done?'（已完成）':''}</label>)}
      </details>
      <div className="line"><b>锁定时段</b><button type="button" className="text" onClick={()=>{
        const start=item.earliest||w.anchor+'T09:00'
        field('locked',[...item.locked,{start,end:addMinutes(start,Number(item.minutes)||30)}])
      }}><Plus size={15}/>添加锁定</button></div>
      {item.locked.map((b,i)=><div key={i} className="flex locked">
        {['start','end'].map(k=><label key={k}>{k==='start'?'开始':'结束'}<input type="datetime-local" required value={b[k]}
          onChange={e=>updateLock(i,k,e.target.value)}/></label>)}
        <Icon label="移除锁定" onClick={()=>field('locked',item.locked.filter((_,n)=>n!==i))}><X/></Icon>
      </div>)}
      {item.sourceId&&<small>关联资料 · {item.sourceId}</small>}
      </>:<div className="two">{['start','end'].map(k=><label key={k}>{k==='start'?'开始时间':'结束时间'}
        <input type="datetime-local" required value={item[k]} onChange={e=>field(k,e.target.value)}/></label>)}</div>}
      {error&&<p className="warning" role="alert">{error}</p>}
      <div className="form-actions">
        {overlay.item&&<button type="button" className="text danger" onClick={remove}><Trash2 size={16}/>移除</button>}
        <button type="button" className="secondary" onClick={close}>取消</button>
        <button className="primary">{overlay.item?'更新草案':'加入草案'}</button>
      </div>
    </form>
  </Modal>
}

export function CalendarImport(){
  const {overlay,overlayFor,state:s,close,act,save,notify,setWork,work,setPrefs}=useDesk()
  const mac=overlay.kind==='mac'
  const [anchor,choose]=useState(overlay.date||work.anchor)
  const [status,setStatus]=useState(null), [preview,setPreview]=useState(null)
  const [name,setName]=useState('')
  useEffect(()=>{
    if(mac)api('calendar/status').then(setStatus).catch(e=>setStatus({status:'unavailable',message:e.message}))
  },[mac])
  const spanDays=mac?28:120
  const rows=preview?[...new Map(preview.busy.map(b=>[b.id,b])).values()]:[]
  const ids=new Set(rows.map(v=>v.id))
  const replacing=b=>mac&&isMac(b)&&inWindow(b,anchor,28)||ids.has(b.id)
  const old=s.busy.filter(replacing).length
  const busy=entries=>[...entries.filter(b=>!replacing(b)),...rows].sort(byStart)
  const affected=s.blocks.filter(b=>rows.some(m=>overlaps(m,b))).length
  async function apply(clear){
    const merge=clear?items=>items.filter(b=>!isMac(b)):busy
    const patch={busy:merge(s.busy)}
    if(mac)patch.settings={...s.settings,useMac:!clear}
    const next=await save(patch)
    if(mac)setPrefs(p=>({...p,settings:{...p.settings,useMac:!clear}}))
    setWork(w=>({...w,busy:w.dirty?merge(w.busy):next.busy,preview:null}))
    close()
    notify(clear?'已关闭自动读取并移除 Mac 占用':mac?'已启用自动读取，Mac 占用仅保留在内存。':'已保存忙碌时段，计划页可重新排程')
  }
  function fileSelected(e){
    const f=e.target.files[0]
    if(!f)return
    e.target.value=''
    setName(f.name);setPreview(null)
    act('读取日历文件',async()=>setPreview(await api('ics/import',{content:await f.text(),anchor})))
  }
  return <Modal title={mac?'读取 Mac 忙闲':'导入 ICS 日历'}>
    <div className="editor">
      <p className="explain">{mac?'macOS 将读取日历的权限称为「完全访问」。Daymark 只取起止时间，统一显示为「日历占用」，不会修改系统日历。首次点「读取并预览」时允许 macOS 询问授权，是否同意由你决定。':
        '选择本机的 .ics 文件，预览忙碌时段。相同编号的事件只保留一份，不写回原始日历。'}</p>
      <label>从哪天起读取<input type="date" required value={anchor} onChange={e=>{if(e.target.value){choose(e.target.value);setPreview(null)}}}/></label>
      <small>{anchor} 至 {shift(anchor,spanDays-1)} · {spanDays} 天</small>
      {mac?<>{status&&<div className="hint">{status.message}</div>}
        <div className="flex wrap-line">
          <button className="primary" onClick={()=>act('等待 Mac 日历',async()=>{
            setPreview(null)
            const r=await api('calendar/read',{anchor,days:28})
            setPreview(r)
          })}><CalendarDays/>读取并预览</button>
          <button className="secondary" onClick={()=>overlayFor({kind:'ics',date:anchor})}><FileUp/>改用 ICS</button>
        </div>
      </>:<label>本机日历文件<input type="file" accept=".ics,text/calendar" onChange={fileSelected}/>{name&&<small>{name}</small>}</label>}
      {preview&&<>
        <Notice lines={preview.warnings}/>
        <div className="line"><b>预览 · {rows.length} 个时段</b><span className="badge">未保存</span></div>
        {rows.length>0&&<div className="import-preview" data-lenis-prevent="">
          {rows.map(b=><div key={b.id}><b>{asBusy(b)}</b><small>{span(b)}</small></div>)}
        </div>}
        <p className="explain">{mac?'确认后启用自动读取，替换这 28 天内的 '+old+' 条 Mac 快照，包括已取消的会议。仅保留在内存，不写入备份。手动与 ICS 记录保留。':
          '已有 '+old+' 条相同编号的记录将被更新。'}</p>
        {affected>0&&<p className="warning">有 {affected} 个已排时段与新占用重合，建议保存后重新预排。</p>}
        <button disabled={!rows.length&&!mac} className="primary" onClick={()=>act('保存忙碌时段',()=>apply(false))}>
          <Check/>{mac?'确认并启用自动读取':'确认保存忙闲'}
        </button>
      </>}
      {mac&&(s.settings.useMac||s.busy.some(isMac))&&<button className="text danger" onClick={()=>{
        if(window.confirm('关闭自动读取，并移除全部 Mac 忙闲快照？不会改动系统日历。'))act('清除忙闲快照',()=>apply(true))
      }}><Trash2 size={16}/>关闭自动读取并移除 Mac 占用</button>}
    </div>
  </Modal>
}

export function Plan(){
  const {state:s,work:w,setWork,stage,overlayFor,act,save,notify,read,navigate}=useDesk()
  const [showDone,show]=useState(false)
  const hasInput=!!w.input.trim()
  const isPreview=!!w.preview
  const unsaved=w.dirty||hasInput||isPreview
  const done=w.tasks.filter(t=>t.done)
  const tasks=w.tasks.filter(t=>!t.done)
  const displayed=w.preview?combined(s,w):s.blocks
  const inRange=b=>inWindow(b,w.anchor,w.days)
  const days=Array.from({length:w.days},(_,i)=>shift(w.anchor,i))
  const scheduled=displayed.filter(b=>inRange(b)&&w.tasks.some(t=>t.id===b.task&&!t.done))
  const dates=days.filter(d=>scheduled.some(b=>inWindow(b,d,1))||w.busy.some(b=>inWindow(b,d,1))||displayed.some(b=>inWindow(b,d,1)))
  const approved=s.blocks.filter(b=>inRange(b)&&s.tasks.some(t=>t.id===b.task&&!t.done))
  const newWork={...w,preview:null}
  async function preview(work){
    let next=work
    if(work.input.trim()){
      next=await parseBatch(work,s.settings)
      setWork(next)
      if(next.input.trim())return
    }
    const {tasks,busy,anchor,days}=next
    const result=await api('plan',{tasks,busy,anchor,days,settings:s.settings})
    setWork({...next,busy:result.refreshedBusy??next.busy,preview:result})
    notify('已预排，确认后才会保存')
  }
  function changeWindow(patch){setWork({...newWork,...patch})}
  function lock(task,block,locked){
    const slots=locked?task.locked.filter(b=>!sameSlot(b,block)):[...task.locked,{start:block.start,end:block.end}]
    const next={...newWork,dirty:true,tasks:replace(w.tasks,{...task,locked:slots})}
    setWork(next)
    act(locked?'解除锁定并重新预排':'锁定并重新预排',()=>preview(next))
  }
  function toggle(t){stage({tasks:replace(w.tasks,{...t,done:!t.done})})}
  function confirmPlan(){
    act('确认计划',async()=>{
      const next=await save({tasks:w.tasks,busy:w.busy,blocks:combined(s,w)})
      setWork(initialPlan(next,w.anchor,w.days))
      notify('已保存本机计划')
    })
  }
  function exportCalendar(){
    act('生成日历',async()=>{
      const {content}=await api('ics/export',{blocks:approved})
      download('daymark-'+w.anchor+'.ics',content,'text/calendar')
      notify('已导出已确认的任务时段')
    })
  }
  return <>
    <div className="toolbar flex wrap-line">
      <button className="primary" onClick={()=>overlayFor({kind:'mac'})}><CalendarDays/>读取 Mac 忙闲</button>
      <button className="secondary" onClick={()=>overlayFor({kind:'ics'})}><FileUp/>导入 ICS</button>
      <button className="secondary" disabled={!approved.length} onClick={exportCalendar}
        title="只导出日期范围内已确认、尚未完成的任务"><Download/>导出已确认 ICS</button>
      <button className="text" onClick={()=>overlayFor({kind:'busy'})}><CalendarPlus/>固定忙碌</button>
    </div>
    <div className="planning-grid">
      <div className="plan-controls">
        <section className="panel">
          <div className="line section-head"><h2>安排时间</h2>{unsaved&&<span className="badge">未保存</span>}</div>
          <div className="window flex">
            <label>起始日期<input type="date" value={w.anchor} onChange={e=>e.target.value&&changeWindow({anchor:e.target.value})}/></label>
            <label>计划范围<select aria-label="计划范围" value={w.days} onChange={e=>changeWindow({days:Number(e.target.value)})}>
              {Array.from({length:28},(_,i)=><option value={i+1} key={i}>{i+1} 天</option>)}
            </select></label>
          </div>
          <label>批量输入 · 每行一件事
            <textarea rows={4} value={w.input} onChange={e=>changeWindow({input:e.target.value})}
              placeholder={'例如，明天 16:00 前核对稿件 45 分钟 #重要\n明天 10:00–11:00 设计评审'}/>
          </label>
          <p className="fine">“明天”相对起始日计算。使用上海时间。
            <button className="text" onClick={()=>navigate('prefs')}>工作时间 {s.settings.start}–{s.settings.end}</button></p>
          <div className="plan-run flex">
            <button className="secondary" disabled={!hasInput} onClick={()=>act('提取安排',async()=>setWork(await parseBatch(w,s.settings)))}>
              提取事项</button>
            <button className="primary" onClick={()=>act('预排日程',()=>preview(w))}><Sparkles/>预排计划</button>
          </div>
          <Notice lines={w.warnings}/>
        </section>
        <section className="list-block">
          <div className="line section-head"><h2>待办 <small>{tasks.length}</small></h2>
            <button className="text" onClick={()=>overlayFor({kind:'task'})}><Plus/>手动添加</button></div>
          {!tasks.length&&<p className="quiet">输入事项或从知识库选择一篇笔记开始。</p>}
          {[...tasks,...(showDone?done:[])].map(t=><div key={t.id} className={'quick-task'+(t.done?' done':'')}>
            <Icon label={(t.done?'恢复 ':'完成 ')+t.title} onClick={()=>toggle(t)}><span className={'tick'+(t.done?' checked':'')}>{t.done&&<Check size={14}/>}</span></Icon>
            <button className="item-title" onClick={()=>overlayFor({kind:'task',item:t})}>
              <b>{t.title}</b><small>{minutesText(t.minutes)} · {priority[t.priority]}{t.due?' · '+dateTime(t.due)+' 前':''}
                {t.depends.length?' · '+t.depends.length+' 项依赖':''}{t.split?' · 可拆分':''}{t.locked.length?' · 已锁定':''}</small>
            </button>
            {t.sourceId&&<Icon label="回查任务来源" onClick={()=>read(t.sourceId)}><ChevronRight/></Icon>}
            <Icon label={'编辑 '+t.title} onClick={()=>overlayFor({kind:'task',item:t})}><Pencil size={15}/></Icon>
          </div>)}
          {done.length>0&&<button className="text" onClick={()=>show(!showDone)}>{showDone?'隐藏':'显示'}已完成 {done.length} 项</button>}
        </section>
        <details className="fold"><summary>固定忙碌 · {w.busy.length} 项</summary>
          <div className="import-preview" data-lenis-prevent="">
            {[...w.busy].sort(byStart).map(b=><div key={b.id} className="line">
              <div><b>{asBusy(b)}</b><small>{span(b)}</small></div>
              {!isMac(b)&&<Icon label={'编辑 '+b.title} onClick={()=>overlayFor({kind:'busy',item:b})}><Pencil/></Icon>}
            </div>)}
          </div>
        </details>
      </div>
      <section className="plan-sheet">
        <div className="line section-head">
          <div><h2>{isPreview?'计划预览':unsaved?'修改待预排':'已确认日程'}</h2>
            <small>{w.anchor} 至 {shift(w.anchor,w.days-1)}</small></div>
          {unsaved&&<button className="text" onClick={()=>{
            if(window.confirm('放弃尚未保存的计划修改和待提取文字？'))setWork(initialPlan(s,w.anchor,w.days))
          }}><RefreshCw size={14}/>放弃草案</button>}
        </div>
        {isPreview?<div className="confirm-row">
          <div><b>{w.preview.blocks.length} 个建议时段</b>
            <p>确认后更新任务与忙碌，替换本窗口待办时段。保留已过去、已完成及窗口外的安排。</p></div>
          <button className="primary" onClick={confirmPlan}><Check/>确认保存计划</button>
        </div>:unsaved&&<p className="hint">任务与忙碌的修改还在草案里。先预排，核对未排入事项后再确认。</p>}
        {isPreview&&<Notice lines={w.preview.warnings}/>}
        {isPreview&&w.preview.unplaced.length>0&&<div className="unplaced">
          <h3>未排入 · {w.preview.unplaced.length}</h3>
          {w.preview.unplaced.map((u,i)=>{
            const task=w.tasks.find(t=>t.id===u.task)
            return <div key={i}><div className="line"><b>{u.title}</b>{task&&<button className="text" onClick={()=>overlayFor({kind:'task',item:task})}>调整任务</button>}</div>
              <p>{u.reason}</p>{u.suggestion&&<small>{u.suggestion}</small>}</div>
          })}
        </div>}
        {!isPreview&&unsaved?null:dates.length?dates.map(day=><div className="plan-day" key={day}>
          <div className="line"><h3>{simpleDate(day)}　{dayName(day)}</h3><button className="text" onClick={()=>overlayFor({kind:'busy',date:day})}><Plus/>占用</button></div>
          <Agenda day={day} lock={lock}/>
        </div>):<Empty title="这个日期范围还没有安排"><p>预排后可以锁定时段，确认保存后再导出 ICS。</p></Empty>}
      </section>
    </div>
  </>
}
