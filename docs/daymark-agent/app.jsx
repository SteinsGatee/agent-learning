import React, { useState, useEffect, useMemo, useRef, createContext, useContext } from 'react';
import { createRoot } from 'react-dom/client';
import { gsap } from 'gsap';
import Lenis from 'lenis';
import {
  ArrowUp, ArrowUpRight, ArrowRight, BookOpen, CalendarDays,
  Check, ChevronRight, ChevronLeft, Clock3, Coffee, Compass, Download, FilePlus,
  FileText, History, LibraryBig, ListChecks, LockKeyhole, NotebookPen,
  Pencil, Plus, RefreshCw, Search, Settings2, ShieldCheck, Sun, Trash2, Undo2,
  UnlockKeyhole, Upload, Users, X, CircleHelp, TriangleAlert, MessageCircle,
  RotateCcw, CalendarPlus, Timer,
} from 'lucide-react';
import { Session } from './nanobot.mjs';
import { Library, decodeSource } from './library.mjs';
import { ask } from './assistant.mjs';
import { dateKey, shift, clock, minutes, duration, planDay, validateTask, validateMeeting, priorityLabel } from './schedule.mjs';
import { blank, example, freshTask, put, pending, toggleDone, validateWorkspace, removeSource, calendar, entryForDraft, reviewBatch } from './workspace.mjs';

const storageKey = 'daymark:workspace:1';
const prefersQuiet = window.matchMedia('(prefers-reduced-motion: reduce)');
const Context = createContext(null);
const useDesk = () => useContext(Context);
const week = '日一二三四五六';
const prettyDate = d => Number(d.slice(5, 7)) + ' 月 ' + Number(d.slice(-2)) + ' 日';
const dueLabel = (task,date) => task.due && (task.due.slice(0,10) === date ? '' : task.due.slice(5,10) + ' ') + task.due.slice(11);
const cx = (...args) => args.filter(Boolean).join(' ');
const uid = () => crypto.randomUUID();
function download(name, body, type) {
  const url = URL.createObjectURL(new Blob([body], { type }));
  const a = document.createElement('a');
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
function initialData() {
  try {
    const text = localStorage.getItem(storageKey);
    if (text) return { state: validateWorkspace(JSON.parse(text)), saved: true };
  } catch { return { state: blank(), saved: false, error: '本机备份读取失败，当前使用临时空间。' }; }
  return { state: blank(), saved: false };
}
function Icon({ label, children, ...props }) {
  return <button type="button" title={label} aria-label={label} className="icon" {...props}>{children}</button>;
}
function Modal({ title, children, wide = false }) {
  const { close } = useDesk();
  const ref = useRef();
  useEffect(() => {
    const dialog = ref.current;
    dialog.showModal();
    document.body.style.overflow = 'hidden';
    return () => { dialog.close();document.body.style.overflow = ''; };
  }, []);
  return <dialog ref={ref} aria-label={title} className={wide?'wide':''} data-lenis-prevent=""
    onCancel={e=>{e.preventDefault();close()}} onClick={e=>{if(e.target===ref.current)close()}}>
    <div className="inside"><header><h2>{title}</h2><Icon label="关闭" onClick={close}><X/></Icon></header>{children}</div>
  </dialog>;
}
function DateChooser() {
  const { date, navigate, today } = useDesk();
  const field = useRef();
  return <div className="date-chooser">
    <Icon label="前一天" onClick={()=>navigate(shift(date,-1))}><ChevronLeft/></Icon>
    <button className="today" onClick={()=>navigate(today)}>今天</button>
    <Icon label="后一天" onClick={()=>navigate(shift(date,1))}><ChevronRight/></Icon>
    <label className="date-picker" title="选择日期"><CalendarDays/>
      <input type="date" aria-label="选择日期" value={date} ref={field} min="1900-01-01" max="9998-12-31"
        onChange={e=>e.target.value&&navigate(e.target.value)}/>
    </label>
  </div>;
}

function Banner() {
  const { date, view } = useDesk();
  const day = new Date(date).getUTCDay();
  return <section className="banner">
    <img src="./shore.svg" className="shore" alt=""/>
    <div className="banner-copy">
      <div className="eyebrow"><span className="orange-dot"/>{date.slice(0,4)} &nbsp; / &nbsp;
        {['SUNDAY','MONDAY','TUESDAY','WEDNESDAY','THURSDAY','FRIDAY','SATURDAY'][day]}</div>
      <h1>{prettyDate(date)}<span>星期{week[day]}</span></h1>
      <div className="stats">
        <span><ListChecks/>已完成 <b>{view.completed.length} / {view.completed.length+view.scheduled.length+view.backlog.length}</b></span>
        <span><Timer/>待专注 <b>{duration(view.focusMinutes)}</b></span>
        <span><Clock3/>空档 <b>{duration(view.freeMinutes)}</b></span>
      </div>
    </div>
    <DateChooser/>
  </section>;
}
function Due({ task }) {
  const { date } = useDesk();
  if (!task.due || task.done) return null;
  return <span className="deadline">{dueLabel(task,date)} 前</span>;
}
function TaskCheck({ task }) {
  const { state, view, update } = useDesk();
  return <button type="button" className={cx('tick',task.done&&'checked')} role="checkbox"
    aria-label={task.title} aria-checked={!!task.done}
    onClick={()=>update(toggleDone(state,task,view),task.done?'已恢复待办':'已完成 · '+task.title)}>
    {task.done&&<Check/>}
  </button>;
}
function AgendaRow({ entry }) {
  const { edit, state, update, date } = useDesk();
  const { task, type, start, end } = entry;
  const meeting = type === 'meeting', pause = type === 'pause', free = type === 'free';
  function pin() {
    const isLocked = type === 'pinned';
    update(put(state,{...task,date,pin:isLocked?null:start}),isLocked?'已解除锁定，可随计划调整':'已锁定 '+clock(start)+'，重排将保留这段时间');
  }
  if (free) return <div className="event free">
    <time>{clock(start)}<span>{clock(end)}</span></time><i className="bullet"/>
    <button className="slot" onClick={()=>edit({...freshTask(date),pin:start,duration:Math.min(30,end-start)})}>
      <Plus/> {end-start} 分钟空档 <span>插入任务</span>
    </button></div>;
  return <div className={cx('event',type)}>
    <time>{clock(start)}<span>{clock(end)}</span></time>
    <i className="bullet"/>
    <div className="event-body">
      {task?<TaskCheck task={task}/>:<i className="event-icon">{meeting?<Users/>:<Coffee/>}</i>}
      {pause?<span className="subject">午休</span>:<button className="subject" onClick={()=>edit(task||state.meetings.find(m=>m.id===entry.id))}>{entry.title}</button>}
      {task&&<Due task={task}/>}
      {meeting&&<span className="meeting-label">会议</span>}
      <small className="event-length">{end-start} 分钟</small>
      {task&&!task.done?<Icon label={(type==='pinned'?'解除锁定':'锁定')+task.title} onClick={pin}>
        {type==='pinned'?<LockKeyhole/>:<UnlockKeyhole/>}
      </Icon>:<div className="placeholder"/>}
    </div>
  </div>;
}

function TaskRow({ task, detail }) {
  const { edit } = useDesk();
  return <div className="task-row">
    <TaskCheck task={task}/>
    <button className="task-label" onClick={()=>edit(task)}><strong>{task.title}</strong>
      <small>{detail || (task.date+' · '+duration(task.duration)+' · '+priorityLabel[task.priority])}</small></button>
    <Due task={task}/><Icon label={'编辑'+task.title} onClick={()=>edit(task)}><Pencil/></Icon>
  </div>;
}
function Schedule() {
  const { state, view, edit, open, from, newEntry } = useDesk();
  const [tab,toggle] = useState('agenda');
  const [filter,query] = useState('');
  const entries = [...view.entries,...view.free.map(s=>({...s,type:'free',id:'free-'+s.start}))].sort((a,b)=>a.start-b.start);
  const tasks = state.tasks.filter(t=>t.title.toLowerCase().includes(filter.trim().toLowerCase())).sort((a,b)=>
    Number(!!a.done)-Number(!!b.done)||a.date.localeCompare(b.date));
  return <section className="card planner">
    <div className="plan-head"><div className="switcher">
      <button aria-pressed={tab==='agenda'} onClick={()=>toggle('agenda')}>时间线</button>
      <button aria-pressed={tab==='list'} onClick={()=>toggle('list')}>任务清单</button>
    </div>
    <div className="actions">
      <Icon label="工作时间和排程设置" onClick={()=>open({kind:'hours'})}><Settings2/></Icon>
      <button className="btn" aria-label="导出日历" onClick={()=>open({kind:'calendar'})}><CalendarPlus/><span>导出日历</span></button>
      <button className="btn primary" onClick={newEntry} aria-label="添加任务或会议"><Plus/>添加</button>
    </div></div>
    {tab==='agenda'?<>
      <div className="plan-sub"><span>{clock(state.hours.start)} – {clock(state.hours.end)}　·　{view.exact?'按优先级排程':'分批排程'}</span>
        <button className="link" onClick={()=>open({kind:'replan'})}><RefreshCw/>{from?'从 '+clock(from)+' 起排 · 调整':'重新排程'}</button></div>
      {view.problems.map((t,i)=><div key={i} className="warning"><TriangleAlert/>{t}</div>)}
      {view.backlog.length>0&&<div className="overflow"><b>{view.backlog.length} 项未排入</b>
        {view.backlog.map(b=><TaskRow key={b.task.id} task={b.task} detail={b.reason}/>)}</div>}
      {!view.scheduled.length&&!view.completed.length&&!entries.some(e=>e.type==='meeting')&&
        <div className="empty"><Sun/><h3>这一天还没有安排</h3><p>添加一个任务，或从资料里提取待办。</p></div>}
      <div className="agenda">{entries.map(entry=><AgendaRow key={entry.id} entry={entry}/>)}</div>
    </>:<>
      <div className="search"><Search/><input type="search" placeholder="查找所有日期的任务" aria-label="查找任务"
        value={filter} onChange={e=>query(e.target.value)}/></div>
      <div className="tasks">{tasks.map(t=><TaskRow key={t.id} task={t}/>)}
        {!tasks.length&&<p className="empty">没有匹配的任务。</p>}</div>
      {!!state.meetings.length&&<div className="tasks"><h3>固定会议</h3>
        {state.meetings.filter(m=>m.title.includes(filter.trim())).map(m=>
          <button className="doc" key={m.id} onClick={()=>edit(m)}><Users/><span>{m.title}<small>{m.date} · {clock(m.start)}–{clock(m.end)}</small></span><ChevronRight/></button>)}
      </div>}
    </>}
  </section>;
}

function SourceLinks({ refs }) {
  const { read } = useDesk();
  return <div className="citations">{refs.map(r=>
    <button key={r.source+'/'+r.line} onClick={()=>read(r.source,r.line)}>
      <span>{r.text.slice(0,160)}{r.text.length>160?'…':''}</span>
      <small><FileText/>{r.name} · 第 {r.line} 行 <ArrowUpRight/></small>
    </button>)}</div>;
}
function Copilot() {
  const { state, date, from, library, history, setHistory, session, open, navigate, edit, setSection, mode } = useDesk();
  const [question,input] = useState('');
  const [index,inspect] = useState(-1);
  const [busy,wait] = useState(false);
  const answer = index===-2 ? null : history[index] ?? history.at(-1);
  const area = useRef();
  const suggestions = [
    mode==='sample'?'海报印刷需要什么格式？':'提取资料里的待办',
    '今天还有哪些空档？','安排 30 分钟阅读',
  ];
  function send(q) {
    if (busy||!q.trim())return;
    wait(true);
    let result;
    try {result=ask(q, { state, date, from, session:session.current, library })}
    catch(error) {result={question:q,title:'请检查输入',text:error.message,calls:[]}}
    setHistory(old=>[...old,result].slice(-30));inspect(-1);input('');wait(false);
  }
  function action(a) {
    if(a.kind==='edit')edit(entryForDraft(state,a.draft));
    if(a.kind==='review')open({kind:'review',source:a.source});
    if(a.kind==='reflection'||a.kind==='date'){
      navigate(a.day);setSection(a.kind==='date'?'day':'reflection');
    }
  }
  const accepted=answer?.action?.kind==='edit' && entryForDraft(state,answer.action.draft)!==answer.action.draft;
  const labels = {edit:accepted?'查看已加入安排':'审阅草稿',review:'核对候选',reflection:'写复盘',date:'查看当天'};
  return <section className="card assistant">
    <div className="card-head"><h2><Compass/> 工作助理</h2>
      <span className="tag"><i/>本地运行</span></div>
    {answer?<div className="answer" key={history.length+'-'+index}>
      <div className="dialogue"><small>{answer.question}</small>
        <Icon label="收起回答" onClick={()=>inspect(-2)}><X/></Icon></div>
      <h3>{answer.title}</h3><p>{answer.text}</p>
      {answer.refs&&<SourceLinks refs={answer.refs}/>}
      {!!answer.rows?.length&&<ul>{answer.rows.map((r,i)=><li key={i}>{r}</li>)}</ul>}
      {answer.action&&<button className="link" onClick={()=>action(answer.action)}>{labels[answer.action.kind]}<ArrowRight/></button>}
      <div className="row">{answer.calls.length>0&&<details className="trace"><summary>查看工具记录</summary>
        {answer.calls.map((c,i)=><p key={i}>{c.label} · {c.name}</p>)}</details>}
        {history.length>1&&<select aria-label="切换对话记录" value={index<0?history.length-1:index} onChange={e=>inspect(Number(e.target.value))}>
          {history.map((r,i)=><option key={i} value={i}>{i+1} · {r.question.slice(0,14)}</option>)}</select>}</div>
    </div>:<p className="intro-ask">查找笔记里的原文，或把一件事试着排进今天。</p>}
    {!answer&&history.length>0&&<button className="link" style={{marginBottom:10}} onClick={()=>inspect(-1)}><History/>查看近期回答</button>}
    <form className="composer" onSubmit={e=>{e.preventDefault();send(question)}}>
      <textarea rows={2} id="ask-field" aria-label="问工作助理" ref={area} value={question} maxLength={500}
        placeholder="问资料、找空档、安排任务…"
        onChange={e=>input(e.target.value)} onKeyDown={e=>{
          if(e.key==='Enter'&&!e.shiftKey&&!e.nativeEvent.isComposing){e.preventDefault();send(question)}
        }}/>
      <div className="row"><span className="keycap"><span>⌘ K</span> 唤起助理</span>
        <button className="send" disabled={!question.trim()||busy} aria-label="发送问题"><ArrowUp/></button>
      </div>
    </form>
    <div className="suggestions">{(answer?.refs?.length?['展开这条上下文','提取这份资料的待办']:suggestions).map(q=>
      <button key={q} onClick={()=>send(q)}>{q}<ArrowUpRight/></button>)}</div>
  </section>;
}

function Documents({ expanded=false }) {
  const { state, read, open, library, setSection, proposals } = useDesk();
  const [filter,change] = useState('');
  const shown = expanded?state.sources:state.sources.slice(0,3);
  const hits = expanded&&filter.trim()?library.search(filter,20):null;
  return <section className={cx('card','documents',expanded&&'expanded')}>
    <div className="card-head"><h2><BookOpen/>资料库 <small>{state.sources.length}</small></h2>
      <div className="actions">{expanded&&<button className="btn" onClick={()=>open({kind:'note'})}><FilePlus/>写笔记</button>}
        <button className="link" onClick={()=>open({kind:'import'})}><Upload/>导入</button></div></div>
    {expanded&&<div className="search"><Search/><input type="search" placeholder="搜索资料正文，中英文都可以" aria-label="搜索笔记" value={filter} onChange={e=>change(e.target.value)}/></div>}
    {hits?<><p className="muted">找到 {hits.length} 个相关段落，最多展示 20 条。</p><SourceLinks refs={hits}/></>:
      <div className="doclist">{shown.map(s=><button key={s.id} className="doc" onClick={()=>read(s.id)}>
        <i><FileText/></i><span><b>{s.name}</b>{expanded&&<small>{s.kind}　·　{s.text.split('\n').length} 行</small>}</span><ChevronRight/></button>)}
        {!shown.length&&<div className="empty"><p>导入会议纪要或写一条笔记，就能从原文提取待办。</p></div>}</div>}
    {!!proposals.length&&<button className="inbox" onClick={()=>open({kind:'review'})}><ListChecks/>
      <span>{proposals.length} 条待确认安排</span><ArrowRight/></button>}
    {!expanded&&state.sources.length>3&&<button className="link" onClick={()=>setSection('library')}>查看全部资料 <ArrowRight/></button>}
  </section>;
}

function Reflection() {
  const { date, state, view, update, navigate }=useDesk();
  const saved=state.reflections.find(r=>r.date===date)?.text ?? '';
  const [text,change]=useState(saved);
  const completed=view.completed.map(t=>t.title);
  const remaining=[...view.scheduled.map(e=>e.title),...view.backlog.map(b=>b.task.title)];
  const markdown=['# '+date+' 工作复盘','','## 已完成',...completed.map(t=>'- [x] '+t),
    '','## 未完成',...remaining.map(t=>'- [ ] '+t),'','## 记录',text].join('\n');
  return <section className="card reflection">
    <div className="card-head"><h2><NotebookPen/> 当日复盘</h2>
      <button className="link" onClick={()=>download('daymark-'+date+'.md',markdown,'text/markdown')}><Download/>导出笔记</button>
    </div>
    <div className="two">{[['已完成',completed],['未完成',remaining]].map(([label,list])=>
      <div key={label}><h3>{label} · {list.length}</h3>{list.map((t,i)=><p key={i}>{t}</p>)}{!list.length&&<small>暂无记录</small>}</div>)}</div>
    <label>想留给明天的自己<textarea value={text} rows={5} onChange={e=>change(e.target.value)}
      placeholder="什么值得继续？什么还需要调整？"/></label>
    <div className="row"><small>未完成的任务会进入下一工作日，过期项等待重新安排。</small>
      <button className="btn primary" disabled={text===saved}
        onClick={()=>update({...state,reflections:[...state.reflections.filter(r=>r.date!==date),{date,text}]},'已记录复盘')}>记下复盘</button></div>
    {!!state.reflections.length&&<details><summary>其他日期的复盘</summary>
      {state.reflections.map(r=><button key={r.date} className="doc" onClick={()=>navigate(r.date)}>{r.date}<ChevronRight/></button>)}
    </details>}
  </section>;
}

function Edit({ original }) {
  const { state, update, date, close, read, navigate } = useDesk();
  const [current,set]=useState(original);
  const [error,warn]=useState('');
  const [removing,remove]=useState(false);
  const meeting=current.type==='meeting';
  const key=meeting?'meetings':'tasks';
  const exists=state[key].some(t=>t.id===current.id);
  const field=(name,value)=>set(d=>({...d,[name]:value}));
  const source=state.sources.find(s=>s.id===current.origin?.source);
  function changeType() {
    set(meeting?
      {...freshTask(current.date),title:current.title,id:current.id,origin:current.origin,duration:current.end-current.start,pin:current.start}:
      {type:'meeting',title:current.title,id:current.id,date:current.date,origin:current.origin,
       start:current.pin??600,end:Math.min((current.pin??600)+current.duration,1439)});
  }
  function submit(e) {
    e.preventDefault();
    try {
      const { warning,...item }=current;
      if(meeting) validateMeeting(item); else validateTask(item);
      const next=put(state,item);
      const simulated=planDay(next,item.date);
      if (simulated.problems.some(p=>p.includes(item.title)) && !error) {
        warn(simulated.problems.join('。')+'。再次确认可保留冲突。');return;
      }
      update(next,exists?'已更新安排':'已加入日程');
      if (item.date>date || item.type==='meeting' || item.pin!=null) navigate(item.date);
      close();
    } catch(e) {warn(e.message)}
  }
  return <Modal title={exists?'编辑安排':'添加安排'}>
    <form onSubmit={submit} className="sheet" onChange={()=>warn('')}>
      {!exists&&<div className="switcher">
        <button type="button" aria-pressed={!meeting} onClick={()=>meeting&&changeType()}>任务</button>
        <button type="button" aria-pressed={meeting} onClick={()=>!meeting&&changeType()}>固定会议</button>
      </div>}
      {current.warning&&<p className="warning">{current.warning}，请手动校对。</p>}
      <label>名称<input required autoFocus value={current.title} maxLength={200}
        placeholder={meeting?'例会或外出安排':'要完成的一件事'} onChange={e=>field('title',e.target.value)}/></label>
      <label>{meeting?'会议日期':'最早可安排日期'}<input type="date" required value={current.date} onChange={e=>field('date',e.target.value)}/></label>
      {meeting?<div className="two">{[['start','开始'],['end','结束']].map(([k,label])=>
        <label key={k}>{label}<input type="time" value={clock(current[k])} required onChange={e=>e.target.value&&field(k,minutes(e.target.value))}/></label>)}</div>:<>
        <div className="two">
          <label>时长（分钟）<input type="number" min={1} max={720} required value={current.duration||''} onChange={e=>field('duration',Number(e.target.value))}/></label>
          <label>优先级<select value={current.priority} onChange={e=>field('priority',Number(e.target.value))}>
            {[3,2,1].map(n=><option key={n} value={n}>{priorityLabel[n]}</option>)}</select></label>
        </div>
        <label>截止时间（可选）<input type="datetime-local" value={current.due} onChange={e=>field('due',e.target.value)}/></label>
        {!current.done&&<div className="row">
          <label className="check"><input type="checkbox" checked={current.pin!=null}
            onChange={e=>field('pin',e.target.checked?state.hours.start:null)}/>锁定开始时间</label>
          {current.pin!=null&&<input type="time" className="short" aria-label="任务开始时间" required value={clock(current.pin)}
            onChange={e=>e.target.value&&field('pin',minutes(e.target.value))}/>}</div>}
      </>}
      {source&&<button type="button" className="link" onClick={()=>read(source.id,current.origin.line)}><BookOpen/>{source.name} · 第 {current.origin.line} 行</button>}
      {error&&<p role="alert" className="warning">{error}</p>}
      <div className="footer">
        {exists&&<button type="button" className="link danger" onClick={()=>{
          if(!removing){remove(true);return}
          try{update({...state,[key]:state[key].filter(s=>s.id!==current.id)},'已移除安排');close()}catch(e){warn(e.message)}
        }}><Trash2/>{removing?'确认删除':'删除'}</button>}
        <button className="btn primary">{exists?'保存修改':'确认加入'}</button>
      </div>
    </form>
  </Modal>;
}

function Review({ source }) {
  const { state, proposals, edit, update, close, setSection } = useDesk();
  const items=proposals.filter(t=>!source||t.origin.source===source);
  const [ids,choose]=useState([]);
  const [error,warn]=useState('');
  const [conflicts,showConflicts]=useState([]);
  const accepted=items.filter(t=>ids.includes(t.id));
  function accept() {
    try {
      const {next,conflicts:added}=reviewBatch(state,accepted);
      if(added.length&&!conflicts.length){showConflicts(added);return}
      update(next,'已加入 '+accepted.length+' 条安排');setSection('day');close();
    } catch(e) {warn(e.message)}
  }
  return <Modal title="确认笔记中的安排" wide><div className="sheet">
    <p>对照原文逐条选择。未写时长时按 30 分钟预估。点铅笔可单独修改和确认。</p>
    {!items.length&&<p>没有新的候选。支持 Markdown 未勾选项和行首 TODO。</p>}
    {items.map(t=>{
      const s=state.sources.find(doc=>doc.id===t.origin.source);
      return <div className="candidate" key={t.id}>
        <input type="checkbox" aria-label={'选择'+t.title} checked={ids.includes(t.id)} disabled={!!t.warning}
          onChange={e=>{warn('');showConflicts([]);choose(e.target.checked?[...ids,t.id]:ids.filter(id=>id!==t.id))}}/>
        <div><strong>{t.title}</strong>
          <p>{t.type==='task'?duration(t.duration)+' · '+priorityLabel[t.priority]+(t.due?' · 截止 '+t.due.replace('T',' '):' · '+t.date)+(t.pin!=null?' · 锁定 '+clock(t.pin):''):
            t.date+' · '+clock(t.start)+'–'+clock(t.end)}</p>
          <small>{s.name} · {t.origin.line} 行</small><blockquote>{s.text.split('\n')[t.origin.line-1]}</blockquote>
          {t.warning&&<small className="danger">{t.warning}，点编辑修正后可添加。</small>}
        </div>
        <Icon label={'编辑候选'+t.title} onClick={()=>edit(t)}><Pencil/></Icon>
      </div>
    })}
    {error&&<p className="warning" role="alert">{error}</p>}
    {!!conflicts.length&&<div className="warning" role="alert"><div>
      <strong>新增安排存在冲突</strong>
      {conflicts.map((text,i)=><p key={i}>{text}</p>)}
      <p>可取消勾选或编辑。保留冲突后，需先解决才能导出当天日历。</p>
    </div></div>}
    <div className="footer"><button className="btn" onClick={close}>稍后处理</button>
      <button className="btn primary" disabled={!accepted.length} onClick={accept}>{conflicts.length?'保留冲突并加入':'加入所选'} {accepted.length} 项</button></div>
  </div></Modal>;
}

function Source({ id,line }) {
  const { state, open, update, close, resetChat, edit, date }=useDesk();
  const s=state.sources.find(d=>d.id===id);
  const [confirm,confirmDelete]=useState(false);
  const mark=useRef();
  useEffect(()=>{mark.current?.scrollIntoView({block:'center'})},[line]);
  return <Modal title={s.name} wide><div className="sheet">
    <div className="row"><small>{s.kind}{s.kind.startsWith('nanobot')?' · 仅展示文本投影的行号':''}</small>
      <button className="btn" onClick={()=>open({kind:'review',source:id})}><ListChecks/>提取待办</button></div>
    <div className="reader" tabIndex={0}>{s.text.split('\n').map((text,i)=>
      <div key={i} className={cx('line',line===i+1&&'hit')} ref={line===i+1?mark:null}>
        <small>{i+1}</small><span>{text}</span>
      </div>)}</div>
    <div className="footer">
      <button className="link danger" onClick={()=>{
        if(!confirm){confirmDelete(true);return}
        update(removeSource(state,id),'已移除资料并保留已确认任务');resetChat();close()
      }}><Trash2/>{confirm?'确认删除资料，保留任务':'移除资料'}</button>
      {line&&<button className="btn" onClick={()=>edit({...freshTask(date),title:s.text.split('\n')[line-1].slice(0,200),origin:{source:id,line}})}>
        <Plus/>这行转为任务</button>}
    </div>
  </div></Modal>;
}

function ImportSource({ textMode=false }) {
  const { mode, attach }=useDesk();
  const [files,setFiles]=useState([]), [name,setName]=useState(''), [body,change]=useState('');
  const [error,warn]=useState(''), [busy,wait]=useState(false);
  async function read(list) {
    if(!list.length||busy)return;
    wait(true);warn('');setFiles([]);
    try {
      const docs=[];
      for(const f of list) {
        if(f.size>1024*1024)throw Error(f.name+' 超过 1 MB，请先拆分。');
        docs.push(decodeSource(f.name,await f.text()));
      }
      setFiles(docs);
    }catch(e){warn(e.message)}
    finally{wait(false)}
  }
  return <Modal title={textMode?'写一条笔记':'导入资料'}>
    <form className="sheet" onSubmit={e=>{
      e.preventDefault();
      try{attach(textMode?[decodeSource((name.trim()||'新笔记')+'.md',body)]:files)}catch(e){warn(e.message)}
    }}>
      {mode==='sample'&&<p className="info">资料会放入独立的「我的空间」，不会和示例混在一起。</p>}
      {textMode?<><label>笔记名称<input value={name} maxLength={120} onChange={e=>setName(e.target.value)} placeholder="周会记录"/></label>
        <label>正文<textarea value={body} rows={9} required placeholder={'每项待办独占一行，例如\n- [ ] 17:00 前 提交本周总结 45分钟 #重要'}
          onChange={e=>change(e.target.value)}/></label></>:<>
        <label className="drop" onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault();read([...e.dataTransfer.files])}}>
          <Upload/>{busy?'正在读取…':'选取或拖入资料'}
          <small>Markdown · TXT · nanobot JSONL / JSON</small>
          <input type="file" aria-label="选取笔记" multiple accept=".md,.markdown,.txt,.jsonl,.json" disabled={busy}
            onChange={e=>{read([...e.target.files]);e.target.value=''}}/>
        </label>
        <p>每个文件最多 18 万字。nanobot 支持 memory/history.jsonl 和包含 messages 的会话 JSON，仅提取文本，不执行工具调用。</p>
        {files.map(f=><p key={f.id}>{f.name} · {f.text.length} 字 {f.ignored?' · 忽略 '+f.ignored+' 条无效或非文本记录':''}</p>)}
      </>}
      {error&&<p role="alert" className="warning">{error}</p>}
      <div className="footer"><button className="btn primary" disabled={busy||(!textMode&&!files.length)}>
        {textMode?'保存到我的空间':'确认导入 '+files.length+' 份资料'}</button></div>
    </form>
  </Modal>;
}

function Hours() {
  const { state,update,close }=useDesk();
  const [h,select]=useState(state.hours),[error,warn]=useState('');
  function at(k,label) {
    return <label>{label}<input type="time" required value={clock(h[k])} onChange={e=>e.target.value&&select({...h,[k]:minutes(e.target.value)})}/></label>;
  }
  return <Modal title="工作时段"><form className="sheet" onSubmit={e=>{
    e.preventDefault();try{update({...state,hours:h},'已按新时段排程');close()}catch(err){warn(err.message)}
  }}>
    <p>设置适用于当前空间的所有日期。排程会避开固定会议、锁定任务和午休。</p>
    <div className="two">{at('start','开始工作')}{at('end','结束工作')}</div>
    <label className="check"><input type="checkbox" checked={h.lunch} onChange={e=>select({...h,lunch:e.target.checked})}/>保留午休</label>
    {h.lunch&&<div className="two">{at('lunchStart','午休开始')}{at('lunchEnd','午休结束')}</div>}
    {error&&<p className="warning">{error}</p>}
    <div className="footer"><button className="btn primary">应用并重排</button></div>
  </form></Modal>;
}

function Replan() {
  const { state,date,today,from,replan,view,close }=useDesk();
  const now=new Date();
  const [point,select]=useState(date===today?Math.min(1439,now.getHours()*60+now.getMinutes()):from||state.hours.start);
  const proposal=useMemo(()=>planDay(state,date,point),[state,date,point]);
  return <Modal title="重新排程"><div className="sheet">
    <label>未锁定任务的最早开始时间<input type="time" value={clock(point)} onChange={e=>e.target.value&&select(minutes(e.target.value))}/></label>
    <p>固定和已完成的安排保留原时段。起点只影响当前日期的预览，切换日期时恢复全天。</p>
    <div className="info"><b>可安排 {proposal.scheduled.length} 项，未排入 {proposal.backlog.length} 项</b>
      <p>可用空档由 {duration(view.freeMinutes)} 变为 {duration(proposal.freeMinutes)}。</p></div>
    {proposal.backlog.map(({task,reason})=><p key={task.id}>{task.title} · {reason}</p>)}
    <div className="footer"><button className="btn" onClick={()=>{replan(0);close()}}>恢复全天</button>
      <button className="btn primary" onClick={()=>{replan(point);close()}}>按此时间重排</button></div>
  </div></Modal>;
}

function CalendarExport() {
  const { date,view,close }=useDesk();
  const entries=view.entries.filter(e=>!['pause','done'].includes(e.type));
  return <Modal title="核对日历文件"><div className="sheet">
    <p>{date} · 当地时间。仅包含下面的标题及起止时间，下载后由你自行导入日历。</p>
    {view.problems.map((m,i)=><div className="warning" key={i}>{m}</div>)}
    {entries.map(e=><div className="calendar-entry" key={e.id}><small>{clock(e.start)}–{clock(e.end)}</small>{e.title}</div>)}
    {!entries.length&&<p>当天还没有待办或会议。</p>}
    <small>已完成、未排入的任务和午休不会写入。日历应用可能重复导入同一份文件。</small>
    <div className="footer"><button className="btn primary" disabled={!entries.length||!!view.problems.length}
      onClick={()=>{download('daymark-'+date+'.ics',calendar(view),'text/calendar;charset=utf-8');close()}}>
      <Download/>确认下载 ICS</button></div>
  </div></Modal>;
}

function Data() {
  const { state,mode,persist,saveChoice,restore,close,clearWorkspace,session }=useDesk();
  const [error,warn]=useState(''), [pending,preview]=useState(null);
  const personal=mode==='personal';
  async function load(e){
    const f=e.target.files[0];if(!f)return;
    warn('');preview(null);e.target.value='';
    try{
      if(f.size>5*1024*1024)throw Error('备份超过 5 MB。');
      const data=validateWorkspace(JSON.parse(await f.text()));
      preview({ type:'restore',data,detail:f.name+' · '+data.sources.length+' 份资料、'+data.tasks.length+' 项任务。将替换「我的空间」的内容。' });
    }catch(e){warn(e instanceof SyntaxError?'JSON 文件格式有误。':e.message)}
  }
  function save(body,name){download(name,JSON.stringify(body,null,2),'application/json')}
  return <Modal title="空间与数据"><div className="sheet">
    <p>正在使用{personal?'我的空间':'演示空间'}。个人资料仅留在当前页面，除非你主动开启本机保存。备份是明文文件，请妥善保管。</p>
    {personal&&<label className="check info"><input type="checkbox" checked={persist}
      onChange={e=>{try{saveChoice(e.target.checked)}catch(e){warn(e.message)}}}/>在此浏览器自动保存我的空间</label>}
    {personal&&<small>关闭会移除此浏览器中的副本，保留本页数据。助手问答仅驻留本页。本机副本未加密，使用共享设备时建议关闭。</small>}
    <button className="doc" onClick={()=>save(state,(personal?'daymark':'daymark-example')+'.json')}>
      <Download/><span>下载当前空间备份<small>笔记、任务、会议、时段和复盘</small></span></button>
    <label className="doc upload-file"><Upload/><span>恢复个人空间<small>预览后替换，支持 Daymark JSON</small></span>
      <input type="file" accept=".json" aria-label="选择 Daymark 备份" onChange={load}/></label>
    {session.current.messages.length>0&&<button className="doc" onClick={()=>save(session.current.snapshot(),'daymark-session.json')}>
      <MessageCircle/><span>导出本页问答<small>nanobot SessionPayload 文本投影</small></span></button>}
    <button className="doc danger" onClick={()=>preview({type:'clear',detail:personal?
      '确认彻底清空个人空间及其本机副本？这个操作无法撤销。':'确认还原示例内容？个人空间不受影响。'})}>
      <RotateCcw/>{personal?'清空我的空间':'重置示例'}</button>
    {pending&&<div className="info"><p>{pending.detail}</p>
      <div className="footer"><button className="btn" onClick={()=>preview(null)}>取消</button>
        <button className="btn primary" onClick={()=>{
          try{pending.type==='restore'?restore(pending.data):clearWorkspace();close()}catch(e){warn(e.message)}
        }}>{pending.type==='restore'?'确认恢复':'确认清除并重置'}</button></div></div>}
    {error&&<p role="alert" className="warning">{error}</p>}
  </div></Modal>;
}

function Help() {
  return <Modal title="使用 Daymark"><div className="sheet">
    <h3>用自己的资料开始</h3><p>切换到「我的空间」，写下笔记或导入文件。每个 Markdown 未勾选项都可以核对后添加。相对日期以屏幕所选日期为准。</p>
    <pre>{'- [ ] 15:00 前 校对封面 45分钟 #重要\n- [ ] 明天 10:00–10:30 选题会'}</pre>
    <h3>安排顺序</h3><p>重要、普通、可延后分别计 9、4、1 分，当天到期翻倍。先避开固定会议、已完成时段、手动锁定和午休，再找总分最高的可行组合。单批至多 14 项，更多按分值和截止时间分批处理。过期任务需要手动改期。每个日期单独试排，未完成的灵活任务也会参与后续日期的试排。</p>
    <h3>工作助理</h3><p>用关键词检索、规则路由和排程算法在浏览器里处理。可问“有什么空档？”“安排 30 分钟整理书架”“哪些任务没排上？”查资料时点击片段定位原文。</p>
    <p>基于 <a href="https://github.com/HKUDS/nanobot" target="_blank" rel="noreferrer">HKUDS/nanobot</a> 部分机制移植，详情见
      <a href="https://github.com/SteinsGatee/agent-learning/tree/main/docs/daymark-agent" target="_blank" rel="noreferrer">项目说明 ↗</a>。</p>
  </div></Modal>;
}

function Panel({ value }) {
  switch(value.kind){
    case 'edit': return <Edit original={value.entry}/>;
    case 'replan': return <Replan/>;
    case 'hours': return <Hours/>;
    case 'help': return <Help/>;
    case 'calendar': return <CalendarExport/>;
    case 'read': return <Source {...value}/>;
    case 'import': return <ImportSource/>;
    case 'note': return <ImportSource textMode/>;
    case 'review': return <Review source={value.source}/>;
    case 'data': return <Data/>;
  }
}

function App() {
  const [today,setToday]=useState(()=>dateKey());
  const [start,releaseStart]=useState(initialData);
  const [spaces,setSpaces]=useState(()=>({sample:example(today),personal:start.state}));
  const [mode,selectMode]=useState(start.saved?'personal':'sample');
  const [persist,setPersist]=useState(start.saved);
  const [date,setDate]=useState(today), [from,replan]=useState(0);
  const [section,setSection]=useState('day'), [panel,open]=useState(null);
  const [notice,tell]=useState(start.error||''), [undo,setUndo]=useState(null);
  const [history,setHistory]=useState([]);
  const session=useRef(new Session());
  const state=spaces[mode];
  const library=useMemo(()=>new Library(state.sources),[state.sources]);
  const view=useMemo(()=>planDay(state,date,from),[state,date,from]);
  const proposals=useMemo(()=>pending(state,date),[state,date]);
  const close=()=>open(null);
  const read=(id,line)=>open({kind:'read',id,line});
  const edit=entry=>open({kind:'edit',entry});
  const newEntry=()=>edit(freshTask(date));
  const navigate=day=>{if(day!==date){setDate(day);replan(0)}};
  const resetChat=()=>{session.current=new Session();setHistory([])};
  function changeMode(target){
    selectMode(target);setUndo(null);resetChat();setSection('day');setDate(today);replan(0);close();tell('');
  }
  function saveChoice(on){
    if(on)localStorage.setItem(storageKey,JSON.stringify(spaces.personal));
    else localStorage.removeItem(storageKey);
    setPersist(on);
  }
  function update(next,message,target=mode,canUndo=true) {
    validateWorkspace(next);
    if(target==='personal'&&persist){
      try {localStorage.setItem(storageKey,JSON.stringify(next))}
      catch {
        const reason='本机副本写入失败。请先下载备份并关闭自动保存。';
        if (panel && ['edit','hours','note','import','review','data'].includes(panel.kind)) throw Error(reason);
        setUndo(null);tell(reason);return false;
      }
    }
    setUndo(canUndo?{mode:target,data:spaces[target]}:null);
    setSpaces(old=>({...old,[target]:next}));tell(message);return true;
  }
  function attach(docs){
    const s=spaces.personal;
    const unique=docs.filter((d,i)=>![...s.sources,...docs.slice(0,i)].some(o=>o.text===d.text&&o.name===d.name));
    if(!unique.length)throw Error('这些资料已在我的空间。');
    const next={...s,sources:[...unique,...s.sources]};
    validateWorkspace(next);
    update(next,'已导入 '+unique.length+' 份资料','personal');
    if(mode!=='personal'){changeMode('personal');tell('已导入 '+unique.length+' 份资料')}
    setSection('library');
    if(pending(next,mode==='personal'?date:today,unique).length)open({kind:'review',source:unique.length===1?unique[0].id:null});
    else close();
  }
  function restore(data) {
    update(data,'已恢复个人空间','personal',false);changeMode('personal');tell('已恢复个人空间');
  }
  function clearWorkspace() {
    if(mode==='personal'){localStorage.removeItem(storageKey);setPersist(false)}
    setSpaces(old=>({...old,[mode]:mode==='personal'?blank():example(today)}));changeMode(mode);
  }
  useEffect(()=>{
    releaseStart({});
    const timer=setInterval(()=>setToday(dateKey()),60000);
    return ()=>clearInterval(timer);
  },[]);
  useEffect(()=>{
    function keys(e){
      if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'&&!panel){
        e.preventDefault();if(window.innerWidth<=880)setSection('assistant');
        requestAnimationFrame(()=>document.getElementById('ask-field')?.focus());
      }
    }
    document.addEventListener('keydown',keys);
    return ()=>document.removeEventListener('keydown',keys);
  },[panel]);
  useEffect(()=>{
    if(!notice)return;
    const timer=setTimeout(()=>{tell('');setUndo(null)},5200);
    return ()=>clearTimeout(timer);
  },[notice]);
  useEffect(()=>{
    if(prefersQuiet.matches||window.innerWidth<=880||panel)return;
    const lenis=new Lenis({autoRaf:true,lerp:.22,prevent:node=>['TEXTAREA','SELECT','DIALOG'].includes(node.tagName)});
    return ()=>lenis.destroy();
  },[!!panel]);
  useEffect(()=>{
    if(!prefersQuiet.matches)gsap.fromTo('.banner-copy,.main-column,.rail',{opacity:.66,y:5},{opacity:1,y:0,stagger:.035,duration:.24,overwrite:true});
  },[mode,section]);
  const ctx={state,mode,persist,date,today,from,section,setSection,resetChat,history,setHistory,session,open,close,read,
    edit,newEntry,navigate,update,attach,restore,saveChoice,clearWorkspace,view,library,proposals,replan};
  return <Context.Provider value={ctx}>
    <a href="#content" className="skip">跳到主要内容</a>
    <header className="masthead"><div className="wrap head-inner">
      <button className="brand" onClick={()=>{setSection('day');navigate(today)}}><img src="./mark.svg" alt=""/>Daymark</button>
      <nav>{[['day','计划',CalendarDays],['library','资料库',LibraryBig],['reflection','复盘',NotebookPen],['assistant','助理',Compass]].map(([id,name,Logo])=>
        <button key={id} className={cx(section===id&&'active',id==='assistant'&&'mobile-nav')} onClick={()=>setSection(id)}><Logo/>{name}</button>)}</nav>
      <div className="head-tools">
        <div className="switcher"><button aria-pressed={mode==='sample'} onClick={()=>mode!=='sample'&&changeMode('sample')}>示例</button>
          <button aria-pressed={mode==='personal'} onClick={()=>mode!=='personal'&&changeMode('personal')}>我的空间</button></div>
        <Icon label="使用说明" onClick={()=>open({kind:'help'})}><CircleHelp/></Icon>
        <Icon label="空间与数据" onClick={()=>open({kind:'data'})}><Settings2/></Icon>
      </div>
    </div></header>
    <main className="wrap" id="content">
      <Banner/>
      {mode==='personal'&&<div className="personal"><ShieldCheck/>
        {persist?'个人空间已在此浏览器自动保存。':'个人资料仅保留在本页，刷新前请下载备份或开启本机保存。'}
        <button className="link" onClick={()=>open({kind:'data'})}>管理数据</button></div>}
      <div className={cx('columns',section==='assistant'&&'assistant-page')} key={mode}>
        <div className="main-column">
          {section==='library'?<Documents expanded/>:section==='reflection'?<Reflection key={date}/>:<Schedule/>}
        </div>
        <aside className="rail"><Copilot/>{section!=='library'&&<Documents/>}</aside>
      </div>
      <footer><span><ShieldCheck/>浏览器本地处理</span>
        <button className="link" onClick={()=>open({kind:'data'})}>备份与恢复</button>
        <a href="https://github.com/SteinsGatee/agent-learning/tree/main/docs/daymark-agent" target="_blank" rel="noreferrer">GitHub <ArrowUpRight/></a>
      </footer>
    </main>
    {panel&&<Panel key={panel.kind} value={panel}/>}
    {notice&&<div role="status" className="toast">{notice}{undo&&<button onClick={()=>{update(undo.data,'已撤销',undo.mode,false);resetChat()}}><Undo2/>撤销</button>}</div>}
  </Context.Provider>;
}

createRoot(document.getElementById('root')).render(<App/>);
