import { topics, rev, upstream } from './lessons.mjs'
import { experiment } from './engine.mjs'
import { requests, approvalKey } from './control.mjs'

// Replays are experiments, not executable code. Only store schema-checked
// course parameters and the decisions associated with this simulated run.
export const format='agent-dojo/course-v1'
export function capture(result,decisions={}) {
  if(result.waiting)throw Error('请先处理待批请求')
  const votes={}
  if(result.id==='gate')for(const request of requests){
    const key=approvalKey(request,result.config)
    if(['approve','reject'].includes(decisions[key]))votes[key]=decisions[key]
  }
  return {lesson:result.id,params:result.config,votes,passed:result.passed,metrics:result.metrics}
}

export function remember(history,record){
  const next=[...history,record]
  const related=next.filter(r=>r.lesson===record.lesson)
  if(related.length>8){
    // Retain one proof of a pass even after further experiments.
    const old=related[0].passed&&!related.slice(1).some(r=>r.passed)?related[1]:related[0]
    next.splice(next.indexOf(old),1)
  }
  return next
}

export function replay(record) {
  const result=experiment(record.lesson,record.params,record.votes)
  const canonical=capture(result,record.votes)
  if(canonical.passed!==record.passed||JSON.stringify(canonical.metrics)!==JSON.stringify(record.metrics)){
    throw Error('复算结果与存档不一致，检查实验版本或参数')
  }
  return result
}

export function archive(records) {
  const syllabus=topics.map(t=>({
    id:t.id,title:t.title,brief:t.brief,mission:t.mission,starter:t.starter,
    fault:t.fault,reference:t.reference,notes:t.notes,source:upstream+t.chapter+'/code.py'
  }))
  return {format,upstream:rev,syllabus,records}
}

export function loadArchive(text) {
  if(typeof text!=='string'||text.length>300000)throw Error('课程记录过大')
  const input=JSON.parse(text)
  if(input?.format!==format||input.upstream!==rev||!Array.isArray(input.records)||input.records.length>48){
    throw Error('请使用本版课程导出的 JSON')
  }
  return input.records.map(r=>capture(replay(r),r.votes))
}
