import test from 'node:test'
import assert from 'node:assert/strict'
import {models,tools,cases} from './route-data.mjs'
import {hits,indices,record,statistics} from './clinic.mjs'

test('每题与四份实测记录对齐，工具名称在词表中',()=>{
  assert.equal(cases.length,32)
  assert.equal(models.length,4)
  assert.equal(Object.keys(tools).length,10)
  for(const item of cases){
    assert.ok(item.query.trim())
    assert.equal(item.picks.length,models.length)
    for(const name of [item.expected,item.before,item.after,...item.picks.map(p=>p.predicted)]){
      assert.ok(Object.hasOwn(tools,name),'工具名未注册 · '+name)
    }
    for(const p of item.picks){
      assert.ok(Number.isFinite(p.ms)&&p.ms>=0)
      assert.ok(Number.isInteger(p.tokens)&&p.tokens>=0)
    }
  }
})

test('筛选分歧、全错和规则修复按原始逐题记录计算',()=>{
  assert.equal(hits(cases[14]),0)
  assert.ok(indices('zero').includes(14))
  for(const [i,c] of cases.entries()){
    assert.equal(indices('split').includes(i),c.picks.some(p=>p.predicted!==c.picks[0].predicted))
    assert.equal(indices('zero').includes(i),c.picks.every(p=>p.predicted!==c.expected))
    assert.equal(indices('fixed').includes(i),c.after===c.expected&&c.before!==c.expected)
  }
})

test('模型命中、两版规则命中和延时中位数可独立复算',()=>{
  const summary=statistics()
  assert.equal(summary.length,models.length+2)
  for(const [i,m] of models.entries()){
    const r=summary[i]
    assert.equal(r.label,m.label)
    assert.equal(r.quant,m.quant)
    const times=cases.map(c=>c.picks[i].ms).sort((a,b)=>a-b)
    assert.equal(r.median,(times[15]+times[16])/2)
    assert.equal(r.correct,cases.reduce((n,c)=>n+Number(c.picks[i].predicted===c.expected),0))
  }
  for(const [i,k] of ['before','after'].entries()){
    assert.equal(summary[4+i].correct,cases.filter(c=>c[k]===c.expected).length)
    assert.equal(summary[4+i].median,undefined)
  }
})

test('重做保留首次答案，未答题不进入错题集',()=>{
  const correct=cases[14].expected
  const wrong=cases[14].picks[0].predicted
  const a=record(undefined,wrong,2)
  const b=record(a,correct,0)
  assert.equal(b.first,wrong)
  assert.equal(b.pick,correct)
  assert.equal(b.guess,0)
  assert.deepEqual(indices('missed',new Map([[14,b],[0,record(null,cases[0].expected,null)]])),[14])
  assert.deepEqual(indices('missed',new Map()),[])
})
