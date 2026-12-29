import React,{createContext,useContext,useEffect,useRef} from 'react'
import {AlertTriangle,ArrowUpRight,BookOpen,ChevronLeft,ChevronRight,FileText,X} from 'lucide-react'

export const Desk=createContext(null)
export const useDesk=()=>useContext(Desk)
export const toneLabels={direct:'直接清楚',warm:'温和自然',formal:'正式稳妥'}
export const lengthLabels={short:'简洁',normal:'常规'}
export const formatLabels={chat:'消息',email:'邮件',summary:'小结',followup:'跟进'}
export const priority=['','可延后','普通','重要']
export const id=()=>crypto.randomUUID()
export const shift=(day,n)=>new Date(Date.parse(day)+n*86400000).toISOString().slice(0,10)
export const addMinutes=(stamp,n)=>new Date(Date.parse(stamp+':00Z')+60000*n).toISOString().slice(0,16)
export const dayName=date=>'星期'+'日一二三四五六'[new Date(date).getUTCDay()]
export const simpleDate=date=>Number(date.slice(5,7))+'月'+Number(date.slice(8,10))+'日'
export const dateTime=stamp=>stamp.replace('T',' ').slice(0,16)
export const minutesText=n=>n>=60?Math.floor(n/60)+' 小时'+(n%60?' '+n%60+' 分':''):n+' 分钟'
export const neat=list=>[...new Set(list.map(v=>v.trim()).filter(Boolean))]
export const blankTask=()=>({id:id(),title:'',minutes:30,priority:2,earliest:'',due:'',period:'any',depends:[],split:false,chunk:15,locked:[],done:false})
export const blankRequest=()=>({prompt:'',format:'chat',audience:'',facts:'',tone:'',length:'',subject:''})
export const blankWriter=()=>({id:null,title:'',text:'',request:blankRequest(),sourceIds:[],auto:false,hits:[],trace:[],warnings:[],mode:'',dirty:false})
export const initialPlan=(s,anchor=s.today,days=7)=>({anchor,days,tasks:s.tasks,busy:s.busy,input:'',warnings:[],preview:null,dirty:false})
export const privateNote=token=>String(token).startsWith('local-')

export async function api(name,data){
  let res
  try{
    res=await fetch('/api/'+name,data===undefined?{cache:'no-store'}:{
      method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)
    })
  }catch{throw Error('无法连接本机服务，请确认 Daymark 正在运行。')}
  let result
  try{result=await res.json()}catch{throw Error('没有收到本机服务的有效响应。')}
  if(!res.ok||result.error){
    const error=Error(result.error||'请求未完成，请检查输入。')
    error.status=res.status
    throw error
  }
  return result
}
export function download(filename,text,mime){
  const a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob([text],{type:mime+';charset=utf-8'}))
  a.download=filename
  a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
export function Icon({label,children,...props}){
  return <button className="icon" type="button" aria-label={label} title={label} {...props}>{children}</button>
}
export function Notice({lines}){
  if(!lines?.length)return null
  return <div className="warning" role="status"><AlertTriangle size={17}/><div>{lines.map((s,i)=><p key={i}>{s}</p>)}</div></div>
}
export function Empty({title,children}){
  return <div className="empty"><b>{title}</b>{children}</div>
}
export function Options({items}){
  return Object.entries(items).map(([k,t])=><option key={k} value={k}>{t}</option>)
}
export function OutLink({href,children}){
  if(!href||!/^https?:\/\//i.test(href))return null
  return <a className="inline" href={href} target="_blank" rel="noopener noreferrer">{children}<ArrowUpRight size={14}/></a>
}
export function Modal({title,children,wide=false}){
  const {overlay,close,working,error,conflict}=useDesk()
  const ref=useRef(null)
  useEffect(()=>{
    const d=ref.current
    d.showModal()
    const last=document.body.style.overflow
    document.body.style.overflow='hidden'
    return ()=>{d.close();document.body.style.overflow=last}
  },[])
  return <dialog ref={ref} aria-label={title} className={wide?'wide':''} data-lenis-prevent=""
    onCancel={e=>{e.preventDefault();if(!working)close()}}>
    <div className="modal-head line"><h2>{title}</h2><Icon label="关闭" disabled={!!working} onClick={close}><X/></Icon></div>
    <div className="modal-body" inert={!!working}>{children}</div>
    {(working||error)&&overlay&&<div role="alert" className={'modal-status '+(error?'warning':'')}>{error||working}
      {conflict?' 本页编辑已保留，请先复制修改，关闭窗口后刷新。':''}</div>}
  </dialog>
}
export function DateControl({date,onChange,today}){
  return <div className="date-control flex">
    <Icon label="前一天" onClick={()=>onChange(shift(date,-1))}><ChevronLeft/></Icon>
    <input aria-label="时间线日期" type="date" value={date} onChange={e=>e.target.value&&onChange(e.target.value)}/>
    <Icon label="后一天" onClick={()=>onChange(shift(date,1))}><ChevronRight/></Icon>
    {date!==today&&<button className="text" onClick={()=>onChange(today)}>今天</button>}
  </div>
}
export function NoteRow({note}){
  const {read}=useDesk()
  const local=privateNote(note.id)
  return <button className="doc-row" onClick={()=>read(note.id)}>
    <i>{local?<FileText/>:<BookOpen/>}</i><span><b>{note.title}</b>
      <small>{local?'私人笔记':note.group}{note.section?' · '+note.section:''}</small></span><ChevronRight size={15}/>
  </button>
}
