import React,{useEffect,useState} from 'react'
import {ArrowRight,BookMarked,BookOpen,Check,ChevronRight,Clipboard,Download,Feather,FilePlus2,
  Files,NotebookPen,Pencil,Plus,Search,ShieldCheck,Sparkles,Trash2,X} from 'lucide-react'
import {useDesk,api,id,Modal,Notice,Icon,Empty,Options,OutLink,blankWriter,formatLabels,
  toneLabels,lengthLabels,privateNote,neat,download} from './common.jsx'

function preview(text,n=150){
  const compact=(text||'').trim().replace(/\s+/g,' ')
  return compact.length>n?compact.slice(0,n)+'…':compact
}
const stamp=s=>new Date(s).toLocaleString('zh-CN',{
  timeZone:'Asia/Shanghai',month:'short',day:'numeric',hour:'2-digit',minute:'2-digit'
})
function NoteResult({note,add}){
  const {read,useSource,overlayFor,writing}=useDesk()
  const local=privateNote(note.id)
  const selected=writing.sourceIds.includes(note.id)
  return <article className="hit">
    <div className="line">
      <div className="eyebrow">{local?'本机私人笔记':note.group||'公开资料'}{note.section?' · '+note.section:''}</div>
      {!add&&<span className="tags">{note.tags.slice(0,2).map(t=><small key={t}>#{t}</small>)}</span>}
    </div>
    <button className="hit-body" onClick={()=>add?add(note):read(note.id)}>
      <b>{note.title}</b>
      {note.text&&<p>{preview(note.text)}</p>}
    </button>
    {add?<button className="text" disabled={selected} onClick={()=>add(note)}>{selected?'已选':'加入来源'}<Plus size={15}/></button>:
      <div className="flex wrap-line">
        <button className="text" onClick={()=>read(note.id)}>查看笔记<ChevronRight/></button>
        <button className="text" onClick={()=>overlayFor({kind:'task',seed:{title:'学习 · '+note.title,sourceId:note.id}})}>安排学习</button>
        <button className="text" onClick={()=>useSource(note)}>用于起草</button>
      </div>}
  </article>
}

function SearchBar({query,input,submit}){
  return <form className="search flex" onSubmit={e=>{e.preventDefault();submit()}}>
    <Search size={18}/><input aria-label="笔记关键词" type="search" placeholder="按标题、主题或正文查找" value={query} onChange={e=>input(e.target.value)}/>
    <button className="primary">搜索</button>
  </form>
}

export function Library(){
  const {state:s,library:l,setLibrary,act,search,overlayFor}=useDesk()
  const [query,input]=useState(l.query)
  const [limit,more]=useState(15)
  useEffect(()=>{input(l.query);more(15)},[l.query])
  const local=l.group==='__local'
  const visible=local?s.notes.filter(n=>!l.query||[n.title,n.text,...n.tags].join(' ').toLowerCase().includes(l.query.toLowerCase())):
    l.hits.filter(n=>!l.group||n.group===l.group)
  const topics=[...new Set([...s.knowledge.groups,...l.hits.filter(n=>!privateNote(n.id)).map(n=>n.group)])].filter(Boolean)
  return <div className="library-layout">
    <div className="shelf">
      <h2>我的资料</h2>
      <p>公开 {s.knowledge.public} 份 · 私人 {s.knowledge.personal} 份</p>
      <button className="secondary" onClick={()=>overlayFor({kind:'note'})}><Plus/>添加私人笔记</button>
      <p className="fine">公开来源只读。私人内容保存在本机，起草时可自行选择引用。</p>
    </div>
    <section>
      <SearchBar query={query} input={input} submit={()=>act('检索笔记',async()=>{
        await search(query);more(15)
      })}/>
      <div className="line filters">
        <span>{l.query?'“'+l.query+'” · ':''}{visible.length} 条{l.query?'命中':'资料'}</span>
        <div className="flex">
          {l.query&&<button className="text" onClick={()=>act('读取目录',()=>search(''))}>清除搜索</button>}
          <select aria-label="资料分组" value={l.group} onChange={e=>{setLibrary({...l,group:e.target.value});more(15)}}>
            <option value="">全部分组</option><option value="__local">本机私人笔记</option>
            {topics.map(g=><option key={g}>{g}</option>)}
          </select>
        </div>
      </div>
      {visible.slice(0,limit).map((n,i)=><NoteResult note={n} key={n.id+'-'+i}/>)}
      {l.loaded&&!visible.length&&<Empty title="没有匹配的笔记"><p>试试其他关键词，或切换分组。</p></Empty>}
      {visible.length>limit&&<button className="more secondary" onClick={()=>more(limit+20)}>显示更多</button>}
    </section>
  </div>
}

export function NoteDetail(){
  const {overlay:{note:n},overlayFor,useSource,state:s}=useDesk()
  const local=privateNote(n.id)
  const privateRecord=s.notes.find(v=>v.id===n.id)
  const practice=Array.isArray(n.practice)?n.practice:[n.practice]
  return <Modal title={local?'私人笔记':'知识库原文'} wide>
    <article className="article">
      <div className="eyebrow">{local?'仅本机':n.group}</div>
      <h2>{n.title}</h2>
      {n.tags.length>0&&<div className="tags">{n.tags.map((tag,i)=><small key={i}>#{tag}</small>)}</div>}
      <div className="flex wrap-line article-actions">
        <button className="primary" onClick={()=>useSource(n)}><Feather/>作为起草来源</button>
        <button className="secondary" onClick={()=>overlayFor({kind:'task',seed:{title:'学习 · '+n.title,sourceId:n.id}})}><BookOpen/>安排学习</button>
        {privateRecord&&<button className="text" onClick={()=>overlayFor({kind:'note',item:privateRecord})}><Pencil/>编辑</button>}
      </div>
      {privateRecord?<p>{privateRecord.text}</p>:<>
        {n.lead&&<p className="lead">{n.lead}</p>}
        {n.points.map(([title,body],i)=><section key={i}><h3>{title}</h3><p>{body}</p></section>)}
        {practice.some(Boolean)&&<section className="exercise"><h3>动手练习</h3>{practice.map((v,i)=>v?<p key={i}>{v}</p>:null)}</section>}
        <div className="flex wrap-line"><OutLink href={n.url}>原笔记</OutLink><OutLink href={n.source}>原片</OutLink></div>
      </>}
    </article>
  </Modal>
}

export function NoteEditor(){
  const {state:s,overlay,act,save,close,notify,setLibrary}=useDesk()
  const old=overlay.item
  const [title,setTitle]=useState(old?.title||'')
  const [body,text]=useState(old?.text||'')
  const [tags,tag]=useState(old?.tags.join('，')||'')
  function submit(e){
    e.preventDefault()
    act('保存私人笔记',async()=>{
      if(!title.trim()||!body.trim())throw Error('请填写笔记标题与正文。')
      const note={id:old?.id||'local-'+id(),title:title.trim(),text:body.trim(),tags:neat(tags.split(/[,，、\n]+/))}
      await save({notes:old?s.notes.map(n=>n.id===old.id?note:n):[note,...s.notes]})
      setLibrary(l=>({...l,query:'',group:'__local',hits:[note,...l.hits.filter(h=>h.id!==note.id)],loaded:false}))
      close();notify('私人笔记已保存在本机')
    })
  }
  return <Modal title={old?'编辑私人笔记':'写一份私人笔记'}>
    <form className="editor" onSubmit={submit}>
      <label>标题<input autoFocus required value={title} placeholder="这份笔记关于什么？" onChange={e=>setTitle(e.target.value)}/></label>
      <label>正文<textarea rows={11} required value={body} placeholder="写下要点、出处或自己的想法…" onChange={e=>text(e.target.value)}/></label>
      <label>标签<input value={tags} placeholder="例如，学习，电商，复盘" onChange={e=>tag(e.target.value)}/></label>
      <p className="fine">仅写入本机知识库，不会发布或发送。</p>
      <div className="form-actions">
        <button type="button" className="secondary" onClick={close}>取消</button>
        <button className="primary"><Check/>保存笔记</button>
      </div>
    </form>
  </Modal>
}

export function SourcePicker(){
  const {state:s,act,close,writing:w,setWriting}=useDesk()
  const [query,setQuery]=useState('')
  const [hits,setHits]=useState([...new Map([...s.notes,...s.suggested].map(n=>[n.id,n])).values()])
  const [picked,setPicked]=useState([])
  function add(note){
    if(w.sourceIds.includes(note.id))return
    setPicked(prev=>prev.some(n=>n.id===note.id)?prev.filter(n=>n.id!==note.id):[...prev,note])
  }
  function submit(){
    act('检索起草资料',async()=>{
      const result=await api('search',{query:query.trim(),limit:query.trim()?100:500})
      setHits([...new Map(result.hits.map(n=>[n.id,n])).values()])
    })
  }
  return <Modal title="选择起草来源" wide>
    <div className="editor">
      <SearchBar query={query} input={setQuery} submit={submit}/>
      <small>先显示私人笔记与推荐资料。留空搜索可以打开完整目录。</small>
      <div className="picker-list" data-lenis-prevent="">
        {hits.map(n=><label key={n.id} className="check source-choice">
          <input type="checkbox" disabled={w.sourceIds.includes(n.id)} checked={w.sourceIds.includes(n.id)||picked.some(h=>h.id===n.id)} onChange={()=>add(n)}/>
          <span><b>{n.title}</b><small>{privateNote(n.id)?'本机私人笔记':n.group}</small></span>
        </label>)}
        {!hits.length&&<p className="quiet">没有匹配的笔记。</p>}
      </div>
      <div className="form-actions"><button className="secondary" onClick={close}>取消</button>
        <button className="primary" disabled={!picked.length} onClick={()=>{
          setWriting({...w,sourceIds:[...w.sourceIds,...picked.map(n=>n.id)],dirty:true,hits:[...picked,...w.hits],warnings:[],trace:[]})
          close()
        }}>添加 {picked.length} 份来源</button>
      </div>
    </div>
  </Modal>
}

export function Writer(){
  const {state:s,writing:w,setWriting:set,names,act,save,notify,read,overlayFor,compose}=useDesk()
  const request=w.request
  const copyArea=React.useRef(null)
  const [more,toggle]=useState(false)
  const edit=fields=>set({...w,...fields,dirty:true,warnings:[],trace:[]})
  const field=(key,value)=>edit({request:{...request,[key]:value}})
  function replace(record){
    if(w.dirty&&!window.confirm('当前有未保存的编辑，是否放弃并切换？'))return
    set(record?{...blankWriter(),...record,mode:'已保存'}:blankWriter())
    toggle(false)
  }
  function make(e){
    e.preventDefault()
    if(w.text.trim()&&!window.confirm('生成新文字会替换右侧当前文稿。是否继续？'))return
    act('在本机起草',()=>compose(w))
  }
  function store(){
    act('保存文稿',async()=>{
      const d={id:w.id||id(),title:w.title.trim()||request.subject.trim()||preview(request.prompt||w.text,30),
        text:w.text,request,sourceIds:w.sourceIds,updated:new Date().toISOString()}
      await save({drafts:[d,...s.drafts.filter(old=>old.id!==d.id)]})
      set({...w,...d,dirty:false})
      notify('文稿已保存在本机')
    })
  }
  function remove(d){
    if(!window.confirm('确定删除「'+d.title+'」？'+(w.id===d.id&&w.dirty?'同时清除这篇未保存的编辑。':'')))return
    act('删除文稿',async()=>{
      await save({drafts:s.drafts.filter(item=>item.id!==d.id)})
      if(w.id===d.id)set(blankWriter())
      notify('已删除文稿')
    })
  }
  async function copy(){
    try{await navigator.clipboard.writeText(w.text);notify('已复制文稿')}
    catch{copyArea.current.select();notify('请按 ⌘ C 或 Ctrl C 复制选中文字')}
  }
  const privateCount=w.sourceIds.filter(privateNote).length
  return <>
    <div className="writer-grid">
      <form className="panel editor" onSubmit={make}>
        <div className="line"><h2>写作要求</h2><button className="text" type="button" onClick={()=>replace(null)}><Plus/>新建</button></div>
        <div className="two">
          <label>文稿类型<select value={request.format} onChange={e=>field('format',e.target.value)}><Options items={formatLabels}/></select></label>
          <label>写给谁<input value={request.audience} onChange={e=>field('audience',e.target.value)} placeholder="同事、合作方…"/></label>
        </div>
        <label>想说什么<textarea required rows={4} value={request.prompt} onChange={e=>field('prompt',e.target.value)}
          placeholder="例如，给项目组写条简短的进度消息，把结论放在开头。"/></label>
        <label>主题<input value={request.subject} onChange={e=>field('subject',e.target.value)} placeholder="可选"/></label>
        <label>补充事实<textarea rows={3} value={request.facts} onChange={e=>field('facts',e.target.value)} placeholder="已确认的数据、节点和下一步…"/></label>
        <div className="line"><b>参考资料</b><button type="button" className="text" onClick={()=>overlayFor({kind:'sources'})}><Plus/>选笔记</button></div>
        {w.sourceIds.map(key=><div className="source-row" key={key}>
          <button type="button" className="item-title" onClick={()=>read(key)}>
            <b>{names.get(key)||key}</b><small>{privateNote(key)?'私人笔记':'知识库'}</small>
          </button>
          <Icon label={'移除来源 '+key} onClick={()=>edit({sourceIds:w.sourceIds.filter(s=>s!==key),hits:w.hits.filter(n=>n.id!==key)})}><X size={15}/></Icon>
        </div>)}
        <label className="check"><input type="checkbox" checked={w.auto} onChange={e=>edit({auto:e.target.checked})}/>自动检索本机知识库</label>
        <details className="fold"><summary>语气和篇幅 · {toneLabels[request.tone||s.profile.tone]} / {lengthLabels[request.length||s.profile.length]}</summary>
          <div className="two">
            <label>语气<select value={request.tone} onChange={e=>field('tone',e.target.value)}><option value="">沿用偏好</option><Options items={toneLabels}/></select></label>
            <label>篇幅<select value={request.length} onChange={e=>field('length',e.target.value)}><option value="">沿用偏好</option><Options items={lengthLabels}/></select></label>
          </div>
        </details>
        <button className="primary" type="submit" disabled={!request.prompt.trim()}><Sparkles/>{w.text?'重新起草':'生成草稿'}</button>
      </form>
      <section className="manuscript panel">
        <div className="line">
          <h2>文稿</h2>
          <span className={'badge'+(w.dirty?'':' saved')}>{w.dirty?'未保存':w.id?'已保存':'空白'}</span>
        </div>
        <input aria-label="文稿标题" className="draft-title" placeholder="给文稿起个标题" value={w.title} onChange={e=>edit({title:e.target.value})}/>
        <textarea className="writing" aria-label="文稿正文" ref={copyArea} placeholder="生成的文字会放在这里。也可以直接写下想法，然后保存或复制。"
          value={w.text} onChange={e=>edit({text:e.target.value})}/>
        <div className="line count-line"><small>{w.text.length} 字{w.mode?' · '+w.mode:''}</small>
          <button className="text" disabled={!w.text.trim()} onClick={()=>act('核对文稿',async()=>{
            const r=await api('check',{text:w.text,request,sourceIds:w.sourceIds})
            set({...w,warnings:r.warnings})
            notify(r.warnings.length?'请核对下方提示':'已完成规则检查，请自行核实关键事实')
          })}><ShieldCheck size={16}/>检查文稿</button>
        </div>
        <Notice lines={w.warnings}/>
        <div className="flex wrap-line output-actions">
          <button className="primary" disabled={!w.text.trim()} onClick={store}><Check/>保存文稿</button>
          <button className="secondary" disabled={!w.text.trim()} onClick={copy}><Clipboard/>复制</button>
          <button className="text" disabled={!w.text.trim()} onClick={()=>overlayFor({kind:'example'})}><BookMarked/>记为风格样例</button>
        </div>
        <small className="fine">{privateCount?'已选 '+privateCount+' 份私人笔记，复制前请检查敏感信息。':'文稿只在本机编辑。'}不会自动发送或加入写作样例。</small>
        {w.trace.length>0&&<details className="fold"><summary>起草记录</summary>{w.trace.map((step,i)=><p key={i}>{step}</p>)}</details>}
      </section>
    </div>
    <section className="history"><div className="line section-head"><h2>已保存文稿 <small>{s.drafts.length}</small></h2>
      {s.drafts.length>6&&<button className="text" onClick={()=>toggle(!more)}>{more?'收起':'查看全部'}</button>}</div>
      {s.drafts.slice(0,more?undefined:6).map(d=><div className="line list-row" key={d.id}>
        <button className="item-title" onClick={()=>replace(d)}><b>{d.title}</b><small>{formatLabels[d.request.format]} · {stamp(d.updated)}</small></button>
        <Icon label={'删除文稿 '+d.title} onClick={()=>remove(d)}><Trash2 size={16}/></Icon>
      </div>)}
      {!s.drafts.length&&<p className="quiet">保存后可以在这里继续编辑。</p>}
    </section>
  </>
}

export function Example(){
  const {state:s,writing,act,save,notify,close,setPrefs}=useDesk()
  const [content,set]=useState(writing.text)
  const current=s.profile.examples
  function submit(e){
    e.preventDefault()
    act('保存风格样例',async()=>{
      const example=content.trim()
      if(current.includes(example))throw Error('这条样例已保存。')
      if(current.length>=12)throw Error('风格样例已满，请先到偏好中移除不再需要的样例。')
      await save({profile:{...s.profile,examples:[...current,example]}})
      setPrefs(p=>({...p,profile:{...p.profile,examples:neat([...p.profile.examples,example])}}))
      close()
      notify('已加入本机写作偏好')
    })
  }
  return <Modal title="保存风格样例">
    <form className="editor" onSubmit={submit}>
      <p className="explain">以后的起草可以参考以下文字。请去掉名字、联系方式或只适合本次沟通的具体信息。</p>
      <label>要保留的段落<textarea rows={10} required value={content} onChange={e=>set(e.target.value)}/></label>
      <small>{content.length} / 1500 字 · 已保存 {current.length} / 12 条</small>
      <div className="form-actions"><button type="button" className="secondary" onClick={close}>取消</button>
        <button className="primary" disabled={content.length>1500||!content.trim()}>确认记住</button></div>
    </form>
  </Modal>
}

export function Preferences(){
  const {state:s,prefs,setPrefs,act,save,notify,setWork,overlayFor}=useDesk()
  const {settings:h,profile:p}=prefs
  const set=(part,k,value)=>setPrefs(x=>({...x,dirty:true,[part]:{...x[part],[k]:value}}))
  const field=(k,value)=>set('profile',k,value)
  const hours=(k,value)=>set('settings',k,value)
  function lunch(on){
    setPrefs(x=>({...x,dirty:true,settings:{...x.settings,breakStart:on?'12:00':'',breakEnd:on?'13:00':''}}))
  }
  const toggle=d=>hours('workdays',h.workdays.includes(d)?h.workdays.filter(n=>n!==d):[...h.workdays,d].sort())
  function submit(e){
    e.preventDefault()
    act('保存偏好',async()=>{
      if(!h.workdays.length)throw Error('至少选择一个工作日。')
      if(h.start>=h.end)throw Error('工作结束时间应晚于开始时间。')
      if(h.breakStart&&(h.breakStart>=h.breakEnd||h.breakStart<h.start||h.breakEnd>h.end))throw Error('请检查午休是否在工作时间内。')
      const profile={...p,avoid:neat(p.avoid.split(/[,，、\n]+/))}
      const patch={settings:h,profile}
      if(!h.useMac&&s.settings.useMac)patch.busy=s.busy.filter(b=>!b.id.startsWith('mac-'))
      const next=await save(patch)
      setPrefs({settings:next.settings,profile:{...next.profile,avoid:next.profile.avoid.join('\n')},dirty:false})
      setWork(w=>({...w,busy:w.dirty?[...w.busy.filter(b=>!b.id.startsWith('mac-')),...next.busy.filter(b=>b.id.startsWith('mac-'))]:next.busy,preview:null}))
      notify('偏好已保存，新的工作时间将在下次预排时生效')
    })
  }
  return <>
    <form onSubmit={submit}>
      <div className="prefs-grid">
        <section className="panel editor">
          <h2>工作时间</h2>
          <span className="fine">时间使用上海时区。忙碌时段、锁定安排和午休都参与日程检查。</span>
          <div className="week" role="group" aria-label="工作日">{Array.from('一二三四五六日',(name,i)=>
            <button type="button" aria-pressed={h.workdays.includes(i+1)} aria-label={'星期'+name} key={i}
              onClick={()=>toggle(i+1)}>{name}</button>)}</div>
          <div className="two">{['start','end'].map(k=><label key={k}>{k==='start'?'上班':'下班'}
            <input type="time" required value={h[k]} onChange={e=>hours(k,e.target.value)}/></label>)}</div>
          <label className="check"><input type="checkbox" checked={!!(h.breakStart||h.breakEnd)} onChange={e=>lunch(e.target.checked)}/>保留午休</label>
          {(h.breakStart||h.breakEnd)&&<div className="two">{['breakStart','breakEnd'].map(k=>
            <label key={k}>{k==='breakStart'?'午休起点':'午休结束'}<input type="time" required value={h[k]} onChange={e=>hours(k,e.target.value)}/></label>)}</div>}
          <label>日程缓冲（分钟）<input type="number" min={0} max={120} required value={h.buffer}
            onChange={e=>hours('buffer',e.target.value===''?'':Number(e.target.value))}/></label>
          <label className="check"><input type="checkbox" checked={!!h.useMac} onChange={e=>hours('useMac',e.target.checked)}/>自动读取已授权的 Mac 日历忙闲</label>
          <p className="fine">{s.calendar?.message} 仅在已获授权时自动刷新。关闭并保存后移除内存中的 Mac 占用，不影响系统日历。</p>
          <button type="button" className="secondary" onClick={()=>overlayFor({kind:'mac',date:s.today})}>管理 Mac 忙闲快照</button>
        </section>
        <section className="panel editor">
          <h2>写作偏好</h2>
          <label>称呼<input value={p.name} required onChange={e=>field('name',e.target.value)}/></label>
          <div className="two">
            <label>日常语气<select value={p.tone} onChange={e=>field('tone',e.target.value)}><Options items={toneLabels}/></select></label>
            <label>默认篇幅<select value={p.length} onChange={e=>field('length',e.target.value)}><Options items={lengthLabels}/></select></label>
            <label>开头问候<input value={p.greeting} onChange={e=>field('greeting',e.target.value)} placeholder="可选"/></label>
            <label>落款<input value={p.signature} onChange={e=>field('signature',e.target.value)} placeholder="可选"/></label>
          </div>
          <label>避免用词 · 每行一个<textarea value={p.avoid} rows={2} onChange={e=>field('avoid',e.target.value)}/></label>
          <label>个人写作规则<textarea value={p.rules} rows={3} onChange={e=>field('rules',e.target.value)}
            placeholder="例如，工作消息先给结论，简短直接。"/></label>
          <details className="fold"><summary>风格样例 · {p.examples.length} / 12</summary>
            {p.examples.length===0&&<p>在起草页主动选取适合复用的文稿，再点「记为风格样例」。</p>}
            {p.examples.map((sample,i)=><div key={i} className="example">
              <p>{sample}</p><button type="button" className="text danger" onClick={()=>field('examples',p.examples.filter((_,j)=>j!==i))}>移除样例</button>
            </div>)}
          </details>
        </section>
      </div>
      <div className="form-actions">
        {prefs.dirty&&<button type="button" className="secondary" onClick={()=>setPrefs({settings:s.settings,profile:{...s.profile,avoid:s.profile.avoid.join('\n')},dirty:false})}>放弃修改</button>}
        <button className="primary" disabled={!prefs.dirty}><Check/>保存偏好</button>
      </div>
    </form>
    <Backup/>
  </>
}

function Backup(){
  const {state:s,act,overlayFor}=useDesk()
  function backup(){
    act('准备本机备份',async()=>{
      const full=await api('backup')
      download('daymark-'+s.today+'.json',JSON.stringify(full,null,2),'application/json')
    })
  }
  function select(e){
    const f=e.target.files[0]
    if(!f)return
    e.target.value=''
    act('读取工作区备份',async()=>{
      const data=JSON.parse(await f.text())
      if(!data?.settings||!data.profile||!['tasks','blocks','busy','drafts','notes'].every(k=>Array.isArray(data[k])))
        throw Error('这份文件缺少 Daymark 工作区数据。')
      overlayFor({kind:'restore',data,name:f.name})
    })
  }
  return <section className="history">
    <h2>本机工作区备份与恢复</h2>
    <p className="explain">明文 JSON 包含已保存的任务与时段、手动和 ICS 占用、私人笔记、文稿和写作偏好。不包含 Mac 系统日历或其忙闲快照。请妥善存放文件。</p>
    <div className="flex wrap-line">
      <button className="secondary" onClick={backup}><Download/>导出本机工作区</button>
      <label className="file-button"><Files size={16}/>选择备份恢复<input type="file" accept=".json,application/json" onChange={select}/></label>
    </div>
  </section>
}

export function Restore(){
  const {overlay,act,state:s,close}=useDesk()
  const data=overlay.data
  function apply(){
    act('替换本机工作区',async()=>{
      await api('restore',{rev:s.rev,data})
      window.location.reload()
    })
  }
  return <Modal title="确认替换本机工作区">
    <div className="editor"><b>{overlay.name}</b>
      <p>备份中有 {data.tasks.length} 项任务、{data.blocks.length} 个安排、{data.busy.length} 段忙碌、{data.notes.length} 份私人笔记和 {data.drafts.length} 篇文稿。</p>
      <p className="warning">恢复会覆盖以上本机数据、工作时间和写作偏好，未保存的编辑会丢失。不会改动系统日历和公开资料。建议先导出现有备份。</p>
      <div className="form-actions"><button className="secondary" onClick={close}>取消</button><button className="danger-button" onClick={apply}>确认替换并恢复</button></div>
    </div>
  </Modal>
}
