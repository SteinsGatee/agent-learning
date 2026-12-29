import {readFileSync} from 'node:fs'
import {topics} from './lessons.mjs'
import {benchmarks} from './bench.mjs'
import {experiment,reference} from './engine.mjs'
import {loadArchive,replay} from './records.mjs'

const [file]=process.argv.slice(2)
try{
  if(!file){
    const rows=topics.map(t=>{
      const baseline=experiment(t.id,t.starter)
      const improved=reference(t.id)
      return {lesson:t.id,metric:baseline.metrics[0][0],initial:baseline.metrics[0][1],
        reference:improved.metrics[0][1],passed:improved.passed}
    })
    console.table(rows)
    if(rows.some(r=>!r.passed))process.exitCode=1
  } else if(file==='--bench'){
    console.log(JSON.stringify(benchmarks(),null,2))
  } else {
    const records=loadArchive(readFileSync(file,'utf8'))
    console.table(records.map((record,i)=>{
      const result=replay(record)
      return {index:i+1,lesson:record.lesson,passed:result.passed,events:result.trace.length,
        metric:result.metrics[0][0],value:result.metrics[0][1]}
    }))
    console.log(records.length+' runs reproduced')
  }
}catch(e){
  console.error(e.message)
  process.exitCode=1
}
