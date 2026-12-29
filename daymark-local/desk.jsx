import React,{useEffect,useMemo,useRef,useState} from 'react'
import {createRoot} from 'react-dom/client'
import {gsap} from 'gsap'
import Lenis from 'lenis'
import {ArrowUp,BookOpen,CalendarDays,CalendarPlus,Check,ChevronRight,CircleCheck,CloudOff,
  Feather,FilePlus2,Home,LoaderCircle,LockKeyhole,Plus,RefreshCw,Settings2,Sparkles,X} from 'lucide-react'
import {Desk,useDesk,api,Icon,NoteRow,DateControl,dayName,simpleDate,dateTime,minutesText,
  blankWriter,initialPlan,priority} from './common.jsx'
import {Plan,Agenda,Appointment,CalendarImport,parseBatch} from './planning.jsx'
import {Library,NoteDetail,NoteEditor,Writer,Preferences,SourcePicker,Example,Restore} from './writing.jsx'

const pages=[['today','今天',Home],['plan','计划',CalendarDays],['draft','起草',Feather],['notes','知识库',BookOpen],['prefs','偏好',Settings2]]
const motion=matchMedia('(prefers-reduced-motion:no-preference)')
const profileFields=p=>({...p,avoid:p.avoid.join('\n')})

function Brand(){
  return <div className="brand"><svg width="35" height="35" viewBox="0 0 40 40" aria-hidden="true">
    <rect width="40" height="40" rx="13" fill="#10474b"/>
    <path d="M8 24a12 12 0 1 1 24 0Z" fill="#ffca76"/>
    <path d="M8 29h21m-16 4h9" stroke="#fff5d5" strokeWidth="2" strokeLinecap="round"/>
  </svg>Daymark</div>
}

function Navigation(){
  const {state:s,page,navigate,work,writing,prefs}=useDesk()
  const flags={plan:work.dirty||work.input.trim(),draft:writing.dirty,prefs:prefs.dirty}
  return <>
    <aside className="sidebar">
      <Brand/>
      <nav aria-label="主要功能">{pages.map(([key,name,Logo])=>
        <button key={key} aria-current={page===key?'page':undefined} onClick={()=>navigate(key)}>
          <Logo/><span>{name}</span>{flags[key]&&<i title="有未保存修改" aria-label="有未保存修改"/>}
        </button>)}</nav>
      <div className="identity">
        <div className="model-state"><i className={s.model.ready?'on':''}/>{s.model.ready?'模型已就绪':'本机模型未就绪'}</div>
        <small>{s.model.name||'本机工作区'}</small>
        <button className="account" onClick={()=>navigate('prefs')}>
          <span className="avatar">{Array.from(s.profile.name||'A')[0]}</span>
          <span><b>{s.profile.name||'Akuya'}</b><small>个人空间</small></span><ChevronRight size={16}/>
        </button>
      </div>
    </aside>
    <div className="mobile-brand line"><Brand/><span className="model-state"><i className={s.model.ready?'on':''}/>{s.model.ready?'模型已就绪':'本机工作区'}</span></div>
  </>
}

function PageHead(){
  const {state:s,page,overlayFor,refresh}=useDesk()
  const actions={
    today:['新任务',Plus,()=>overlayFor({kind:'task'})],
    plan:['新任务',Plus,()=>overlayFor({kind:'task'})],
    notes:['写笔记',FilePlus2,()=>overlayFor({kind:'note'})],
  }
  const action=actions[page],Logo=action?.[1]
  return <div className="page-head line">
    <div className="flex"><h1>{pages.find(p=>p[0]===page)[1]}</h1><span className="today-stamp">{simpleDate(s.today)}　{dayName(s.today)}</span></div>
    <div className="flex"><span className="private-label"><LockKeyhole size={14}/>仅在本机</span>
      <Icon label="重新读取本机数据" onClick={refresh}><RefreshCw size={16}/></Icon>
      {action&&<button className="secondary compact" onClick={action[2]}><Logo size={17}/>{action[0]}</button>}
    </div>
  </div>
}

function Launcher(){
  const {state:s,question,setQuestion,route}=useDesk()
  const ref=useRef()
  const count=s.tasks.filter(t=>!t.done).length
  const hour=Number(s.now.slice(11,13))
  const hello=hour<5?'夜深了':hour<11?'早上好':hour<14?'中午好':hour<18?'下午好':'晚上好'
  const examples=[
    ['安排时间','安排 30 分钟学习「'+(s.suggested[0]?.title||'知识库笔记')+'」'],
    ['起草小结','帮我写一篇学习小结，主题是'+(s.suggested[0]?.title||'最近的学习收获')],
    ['查找资料','帮我查找'+(s.suggested[0]?.tags?.[0]||'Agent')+'相关的笔记'],
  ]
  return <section className="welcome" aria-label="个人助理">
    <div className="seascape">
      <div className="salute"><h2>{hello}，{s.profile.name||'Akuya'}</h2>
        <p>{count?'还有 '+count+' 件待办。':'今天从一件小事开始。'}知识库有 {s.knowledge.count.toLocaleString('zh-CN')} 份资料。</p>
      </div>
    </div>
    <form className="ask" onSubmit={e=>{e.preventDefault();if(question.trim())route()}}>
      <div className="ask-line"><Sparkles size={21}/>
        <textarea id="quick" ref={ref} aria-label="告诉 Daymark 你想做什么" rows={2}
          placeholder="想做点什么？安排日程、写一段话，或从笔记找答案…"
          value={question} onChange={e=>setQuestion(e.target.value)}
          onKeyDown={e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.nativeEvent.isComposing){e.preventDefault();e.currentTarget.form.requestSubmit()}}}/>
      </div>
      <div className="line"><div className="flex shortcuts">{examples.map(([title,hint])=>
        <button key={title} type="button" className="chip" onClick={()=>{setQuestion(hint);ref.current.focus()}}>{title}</button>)}</div>
        <div className="flex"><kbd>{/Mac|iPhone|iPad/.test(navigator.platform)?'⌘ K':'Ctrl K'}</kbd>
          <button className="ask-button" type="submit" aria-label="交给 Daymark" disabled={!question.trim()}><ArrowUp/></button>
        </div>
      </div>
    </form>
  </section>
}

function HomePage(){
  const {state:s,navigate,overlayFor,complete,goPlan,goNotes}=useDesk()
  const [date,select]=useState(s.today)
  useEffect(()=>select(s.today),[s.today])
  const open=s.tasks.filter(t=>!t.done).sort((a,b)=>{
    const due=t=>t.due&&t.due.slice(0,10)<=s.today?1:0
    return due(b)-due(a)||b.priority-a.priority||(a.due||'z').localeCompare(b.due||'z')
  })
  const suggested=[...new Map([...s.notes.slice(0,2),...s.suggested].map(n=>[n.id,n])).values()].slice(0,4)
  const mac=s.settings.useMac&&s.calendar?.status==='granted'
  return <>
    <Launcher/>
    <div className="home-grid">
      <section className="today-line">
        <div className="line section-head"><h2>时间线</h2><DateControl date={date} today={s.today} onChange={select}/></div>
        <button className="calendar-call" onClick={()=>overlayFor({kind:'mac',date})}>
          <CalendarDays/><span><b>{mac?'刷新 Mac 忙闲':'读取 Mac 忙闲'}</b>
            <small>{mac?'已连接 · '+s.calendar.count+' 个占用时段 · 仅驻留内存':'只读起止时间，先预览再确认'}</small>
          </span><ChevronRight/>
        </button>
        <Agenda day={date} home/>
        <div className="line calendar-links">
          <button className="text" onClick={()=>goPlan(date)}><CalendarPlus size={17}/>安排这一天</button>
          <button className="text" onClick={()=>overlayFor({kind:'busy',date})}>添加忙碌时段</button>
        </div>
      </section>
      <div className="glance">
        <section>
          <div className="line section-head"><h2>关键行动 <small>{open.length}</small></h2>
            <button className="text" onClick={()=>navigate('plan')}>全部待办 <ChevronRight size={15}/></button></div>
          {open.slice(0,4).map(t=><div className="quick-task" key={t.id}>
            <Icon label={'完成 '+t.title} onClick={()=>complete(t)}><span className="tick"/></Icon>
            <button className="item-title" onClick={()=>overlayFor({kind:'task',item:t})}>
              <b>{t.title}</b><small>{minutesText(t.minutes)}{t.due?' · '+dateTime(t.due)+' 前':''}</small>
            </button><span className={'priority p'+t.priority}>{priority[t.priority]}</span>
          </div>)}
          {!open.length&&<div className="soft-call"><CircleCheck size={20}/><div>
            <b>没有待处理的任务</b><p>把想做的事记下来，再挑个合适的时间。</p>
            <button className="text" onClick={()=>overlayFor({kind:'task'})}><Plus size={15}/>记一件事</button>
          </div></div>}
        </section>
        <section><div className="line section-head"><h2>手边的笔记</h2>
          <button className="text" onClick={()=>goNotes()}>浏览知识库 <ChevronRight size={15}/></button></div>
          {suggested.map(n=><NoteRow note={n} key={n.id}/>)}
          {!suggested.length&&<button className="text" onClick={()=>overlayFor({kind:'note'})}>记下第一条私人笔记</button>}
        </section>
      </div>
    </div>
  </>
}

function Workspace({initial}){
  const [state,setState]=useState(initial)
  const [page,selectPage]=useState('today')
  const [work,setWork]=useState(()=>initialPlan(initial))
  const [writing,setWriting]=useState(blankWriter)
  const [prefs,setPrefs]=useState(()=>({settings:initial.settings,profile:profileFields(initial.profile),dirty:false}))
  const [library,setLibrary]=useState({query:'',hits:[],group:'',loaded:false})
  const [overlay,show]=useState(null)
  const [working,setWorking]=useState('')
  const [error,fail]=useState('')
  const [conflict,markConflict]=useState(false)
  const [tip,notify]=useState('')
  const [question,setQuestion]=useState('')
  const [handoff,setHandoff]=useState(null)
  const lock=useRef(false), pane=useRef(null)
  const names=useMemo(()=>new Map([...state.suggested,...state.notes,...library.hits,...writing.hits].map(h=>[h.id,h.title])),[state,library.hits,writing.hits])
  async function act(label,fn){
    if(lock.current)return
    lock.current=true;setWorking(label);fail('');notify('')
    try{return await fn()}
    catch(e){
      if(e.status===409)markConflict(true)
      fail(e.message||'本次操作未完成')
    }finally{lock.current=false;setWorking('')}
  }
  async function save(patch){
    const updated=await api('save',{rev:state.rev,patch})
    setState(updated)
    return updated
  }
  function close(){show(null);fail('')}
  function overlayFor(value){fail('');show(value)}
  function navigate(key){
    close()
    setHandoff(null)
    selectPage(key)
    window.scrollTo({top:0,behavior:'instant'})
  }
  function refresh(){
    if((writing.dirty||work.dirty||prefs.dirty||work.input.trim()||question.trim()||conflict)&&
      !window.confirm('重新读取会丢弃本页未保存的编辑。确认已经保留需要的内容？'))return
    window.location.reload()
  }
  function stage(patch){
    setWork(prev=>({...prev,...patch,dirty:true,preview:null}))
  }
  function goPlan(anchor){
    if(work.anchor!==anchor)setWork(prev=>({...prev,anchor,preview:null}))
    navigate('plan')
  }
  function goNotes(){navigate('notes')}
  async function search(query){
    const {hits}=await api('search',{query:query.trim(),limit:query.trim()?100:500})
    setLibrary({query,hits,group:'',loaded:true})
  }
  function read(key){
    act('读取笔记',async()=>{
      const note=await api('note',{id:key})
      overlayFor({kind:'read',note})
    })
  }
  function useSource(item){
    const next={...writing,sourceIds:[...new Set([...writing.sourceIds,item.id])],dirty:true,
      hits:[item,...writing.hits.filter(h=>h.id!==item.id)],warnings:[],trace:[]}
    if(!next.request.prompt.trim())next.request={...next.request,prompt:'根据所选笔记整理一段工作消息，先给结论，再列关键依据。'}
    setWriting(next)
    navigate('draft')
    if(!next.text.trim())act('根据笔记起草',()=>compose(next))
    else notify('已加入起草来源，当前文稿仍保留')
  }
  function complete(task){
    act(task.done?'恢复待办':'完成任务',async()=>{
      const toggle=t=>t.id===task.id?{...t,done:!task.done}:t
      const next=await save({tasks:state.tasks.map(toggle)})
      setWork(w=>({...w,tasks:w.dirty?w.tasks.map(toggle):next.tasks,preview:null}))
      notify(task.done?'已恢复为待办':'已完成，可在计划中恢复')
    })
  }
  async function compose(w){
    const data=await api('draft',{request:w.request,sourceIds:w.sourceIds,auto:w.auto})
    setWriting({...w,text:data.text,mode:data.mode,trace:data.trace,warnings:data.warnings,
      sourceIds:[...new Set([...w.sourceIds,...data.hits.map(v=>v.id)])],
      hits:[...data.hits,...w.hits.filter(h=>!data.hits.some(x=>x.id===h.id))],dirty:true})
  }
  function route(){
    const text=question.trim()
    if(!text)return
    act('识别需求',async()=>{
      const result=await api('route',{text})
      const query=result.query||text
      if(result.action==='clarify'){setHandoff(result);return}
      if(result.action==='plan'){
        const next={...work,input:[work.input.trim(),query].filter(Boolean).join('\n')}
        setWork(next)
        navigate('plan');setHandoff(result);setQuestion('')
        setWorking('提取安排')
        const parsed=await parseBatch(next,state.settings)
        setWork(parsed)
      }else if(result.action==='search'){
        setWorking('检索笔记')
        await search(query)
        navigate('notes');setHandoff(result);setQuestion('')
      }else if(result.action==='draft'){
        if(writing.dirty&&!window.confirm('开始新草稿会替换当前未保存的编辑，是否继续？'))return
        const w=blankWriter()
        w.request={...w.request,prompt:query,format:result.format||'chat',audience:result.audience||'',
          facts:result.facts||'',subject:result.subject||''}
        w.auto=/知识库|笔记|学习小结|从原文/.test(query)
        w.dirty=true
        setWriting(w)
        navigate('draft');setHandoff(result);setQuestion('')
        setWorking('准备草稿')
        await compose(w)
      }
    })
  }
  useEffect(()=>{
    if(!tip)return
    const timer=setTimeout(()=>notify(''),4200)
    return ()=>clearTimeout(timer)
  },[tip])
  useEffect(()=>{
    if(page==='notes'&&!library.loaded&&!lock.current)act('读取目录',()=>search(''))
    if(motion.matches){
      const ctx=gsap.context(()=>gsap.fromTo('.surface',{opacity:.75,y:5},{opacity:1,y:0,duration:.25,ease:'power2.out'}),pane)
      return ()=>ctx.revert()
    }
  },[page])
  useEffect(()=>{
    function shortcut(e){
      if((e.metaKey||e.ctrlKey)&&e.key.toLowerCase()==='k'&&!e.repeat&&!lock.current&&!overlay){
        e.preventDefault()
        navigate('today')
        requestAnimationFrame(()=>document.getElementById('quick')?.focus())
      }
    }
    window.addEventListener('keydown',shortcut)
    return ()=>window.removeEventListener('keydown',shortcut)
  },[overlay])
  useEffect(()=>{
    const media=matchMedia('(min-width: 961px) and (pointer:fine) and (prefers-reduced-motion:no-preference)')
    let lenis
    const apply=()=>{
      lenis?.destroy()
      lenis=media.matches&&!overlay?new Lenis({autoRaf:true,lerp:.19,
        prevent:node=>['TEXTAREA','SELECT','INPUT','DIALOG'].includes(node.tagName)||node.hasAttribute?.('data-lenis-prevent')}):null
    }
    apply();media.addEventListener('change',apply)
    return ()=>{lenis?.destroy();media.removeEventListener('change',apply)}
  },[!!overlay])
  const ctx={state,page,navigate,save,act,working,tip,notify,error,conflict,overlay,overlayFor,close,
    question,setQuestion,route,refresh,work,setWork,stage,goPlan,writing,setWriting,compose,names,useSource,
    prefs,setPrefs,library,setLibrary,goNotes,search,read,complete}
  return <Desk.Provider value={ctx}>
    <a className="skip" href="#active">跳到工作区</a>
    <div className="shell" inert={!!working}>
      <Navigation/>
      <main id="active" ref={pane}>
        <div className="content">
          <PageHead/>
          {conflict&&<div className="warning"><p>本机数据已在其他页面更新。这页的编辑仍在，刷新前请先复制需要保留的内容。</p>
            <button className="secondary" onClick={refresh}>刷新</button></div>}
          {handoff&&(handoff.message||handoff.trace?.length>0)&&<section className="handoff">
            <div>{handoff.message&&<p>{handoff.message}</p>}
              {handoff.trace?.length>0&&<details><summary>分流记录</summary>{handoff.trace.map((v,i)=><p key={i}>{v}</p>)}</details>}</div>
            <Icon label="收起提示" onClick={()=>setHandoff(null)}><X/></Icon>
          </section>}
          <div className="surface" key={page}>
            {page==='today'&&<HomePage/>}
            {page==='plan'&&<Plan/>}
            {page==='notes'&&<Library/>}
            {page==='draft'&&<Writer/>}
            {page==='prefs'&&<Preferences/>}
          </div>
        </div>
      </main>
    </div>
    {overlay&&<Overlay key={overlay.kind}/>}
    {!overlay&&(working||tip||error)&&<div className={'toast '+(error?'bad':'')} role={error?'alert':'status'}>
      {working?<LoaderCircle className="spin"/>:error?<CloudOff/>:<Check/>}
      <span>{working||error||tip}</span>
      {!working&&<Icon label="关闭提示" onClick={()=>{fail('');notify('')}}><X/></Icon>}
    </div>}
  </Desk.Provider>
}

function Overlay(){
  const {overlay}=useDesk()
  if(['task','busy'].includes(overlay.kind))return <Appointment/>
  if(['ics','mac'].includes(overlay.kind))return <CalendarImport/>
  if(overlay.kind==='read')return <NoteDetail/>
  if(overlay.kind==='note')return <NoteEditor/>
  if(overlay.kind==='sources')return <SourcePicker/>
  if(overlay.kind==='example')return <Example/>
  if(overlay.kind==='restore')return <Restore/>
  return null
}

function App(){
  const [loaded,setLoaded]=useState(null), [error,fail]=useState('')
  function connect(){fail('');api('state').then(setLoaded).catch(e=>fail(e.message))}
  useEffect(connect,[])
  if(!loaded)return <div className="boot"><Brand/>
    {error?<><p role="alert">{error}</p><button className="primary" onClick={connect}>重新连接</button></>:<p role="status">读取本机工作区…</p>}
  </div>
  return <Workspace initial={loaded}/>
}
createRoot(document.getElementById('root')).render(<App/>)
