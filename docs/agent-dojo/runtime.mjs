// Browser teaching ports of shareAI Lab's s01, s02, s08 and s09.
// See THIRD_PARTY_NOTICES.txt and README.md for provenance and differences.
export const chars = text => Array.from(text).length
const checked = (test, message) => { if (!test) throw Error(message) }

// The response adapter is deterministic in this course. The only callable tools
// are the entries supplied in this in-memory Map. Names never become code.
export function agentLoop({ prompt, decide, handlers, limit }) {
  checked(Number.isInteger(limit) && limit >= 1 && limit <= 12, '轮次预算应在 1 到 12 之间')
  const messages = [{ role:'user', content:[{type:'text', text:prompt}] }]
  const ids = new Set(), turns = []
  for (let i=0; i<limit; i++) {
    const blocks = decide(messages)
    checked(Array.isArray(blocks) && blocks.length > 0, '决策必须返回内容块')
    messages.push({role:'assistant',content:blocks})
    const calls = blocks.filter(b => b.type === 'tool_use')
    if (!calls.length) {
      const answer = blocks.find(b => b.type === 'text')?.text
      return {stop:'answer', answer, messages, turns}
    }
    const results = []
    for (const call of calls) {
      checked(typeof call.id === 'string' && !!call.id && !ids.has(call.id), '工具调用 ID 缺失或重复')
      ids.add(call.id)
      const result = {type:'tool_result', tool_use_id:call.id, is_error:false}
      try {
        const handler = handlers.get(call.name)
        checked(handler, '未注册的工具')
        result.content = handler(call.input)
      } catch (e) {
        result.is_error = true
        result.content = {reason:e.message}
      }
      results.push(result)
      turns.push({call,result})
    }
    messages.push({role:'user', content:results})
  }
  return {stop:'limit', messages, turns}
}

export const catalog = [
  {sku:'M17', product:'雾松随行杯', onHand:32, locked:9},
  {sku:'M18', product:'雾松保温壶', onHand:46, locked:4},
  {sku:'T03', product:'白釉茶碗', onHand:18, locked:12}
]

export const toolArgs = {find:'query', stock:'sku', answer:'value'}

function toolsFor(items) {
  return new Map([
    ['find', ({query}) => {
      const found = items.filter(row => row.product.includes(query))
      checked(found.length, '没有匹配商品，请核对检索词')
      checked(found.length === 1, '命中多件商品，需要更精确的词')
      return {sku:found[0].sku, product:found[0].product}
    }],
    ['stock', ({sku}) => {
      const row = items.find(entry => entry.sku === sku)
      checked(row, '找不到这个 SKU。读取上一步返回的 sku 字段')
      return {sku, onHand:row.onHand, locked:row.locked, available:row.onHand-row.locked}
    }]
  ])
}

// Only a complete $N.field is a reference. Nested properties and arbitrary
// expressions are intentionally not part of this little policy language.
export function resolveArg(arg, messages) {
  if (!arg.startsWith('$')) return arg
  const match = arg.match(/^\$([1-9]\d*)\.([A-Za-z][A-Za-z0-9_]*)$/)
  if (!match) return null
  const result = messages.flatMap(m=>m.content).find(b=>b.type==='tool_result' && b.tool_use_id==='t'+match[1])
  const value = result?.content
  return !result?.is_error && value && Object.hasOwn(value,match[2]) ? value[match[2]] : null
}

export function catalogRun(steps, limit, items=catalog) {
  let cursor=0
  const answer = agentLoop({
    prompt:'雾松随行杯今天还能卖多少件？', limit, handlers:toolsFor(items),
    decide(messages) {
      const next=steps[cursor++]
      if (!next) return [{type:'text',text:null}]
      const value = resolveArg(next.arg,messages)
      if (next.tool==='answer') return [{type:'text',text:value}]
      return [{type:'tool_use', id:'t'+cursor, name:next.tool, input:{[toolArgs[next.tool]]:value}}]
    }
  })
  const expected=items[0].onHand-items[0].locked
  const [lookup,stock]=answer.turns
  const grounded=lookup?.call.name==='find' && lookup.result.content.sku===items[0].sku &&
    stock?.call.name==='stock' && stock.result.content.sku===items[0].sku &&
    !answer.turns.some(t=>t.result.is_error)
  return {...answer,expected,grounded:Boolean(grounded),correct:grounded && String(answer.answer)===String(expected)}
}

export const archive = [
  {id:'R1',title:'海外订单 退货 期限',status:'active',body:'签收起 14 天内申请，须保持原包装。'},
  {id:'R2',title:'海外订单 退货 运费',status:'active',body:'非质量问题的回寄运费由买家承担。'},
  {id:'R3',title:'海外订单 退货 期限 运费',status:'retired',body:'旧版活动条款，签收起 30 天内可包邮寄回。'},
  {id:'R4',title:'境内订单 退货 期限',status:'active',body:'境内商品签收 7 天内可申请退货。'},
  {id:'R5',title:'海外订单 配送',status:'active',body:'跨境配送通常需要 5 至 12 个工作日。'},
  {id:'R6',title:'境内换货 运费',status:'active',body:'换货仅支持同款不同色，仓库承担二次配送。'}
]

function lexemes(text) {
  return text.toLowerCase().match(/[a-z0-9_]{3,}|[\u4e00-\u9fff]{2,}/g) ?? []
}

// Port of s09 keyword_memory_selection with a stable document id as tie-break.
export function keywordRank(records, query) {
  const words = [...new Set(lexemes(query))]
  return records.map(r=>{
    const catalog=(r.title+' '+r.body).toLowerCase()
    const hits=words.filter(w=>catalog.includes(w))
    return {...r,score:hits.length,hits}
  }).filter(r=>r.score>0).sort(order)
}
const order = (a,b) => b.score-a.score || (a.id<b.id?-1:a.id===b.id?0:1)

function tokens(text) {
  return lexemes(text).flatMap(w=>/^[\u4e00-\u9fff]+$/.test(w)
    ? Array.from({length:w.length-1},(_,i)=>w.slice(i,i+2)) : [w])
}

export function bm25Rank(records, query) {
  if (!records.length) return []
  const docs=records.map(r=>tokens(r.title+' '+r.body))
  const mean=docs.reduce((s,d)=>s+d.length,0)/docs.length || 1
  const terms=[...new Set(tokens(query))]
  const weights=new Map(terms.map(t=>{
    const df=docs.filter(d=>d.includes(t)).length
    return [t,Math.log(1+(docs.length-df+.5)/(df+.5))]
  }))
  return records.map((r,i)=>{
    const words=docs[i], hits=[]
    let score=0
    const k1=1.2, b=.75
    for(const t of terms){
      const tf=words.reduce((n,w)=>n+(w===t?1:0),0)
      if(!tf)continue
      hits.push(t)
      score+=weights.get(t)*tf*(k1+1)/(tf+k1*(1-b+b*words.length/mean))
    }
    return {...r,score,hits}
  }).filter(r=>r.score>0).sort(order)
}

export function retrieve({query,k,algorithm,active}) {
  const records=archive.filter(r=>!active || r.status==='active')
  const ranked=(algorithm==='bm25'?bm25Rank:keywordRank)(records,query)
  const chosen=ranked.slice(0,k)
  const hits=chosen.filter(r=>['R1','R2'].includes(r.id)).length
  return {ranked,chosen,precision:chosen.length?hits/chosen.length:0,recall:hits/2,
    stale:chosen.some(r=>r.status!=='active'),size:chosen.reduce((n,r)=>n+chars(r.title+r.body),0)}
}

export const memories = [
  {scope:'persistent',type:'project',name:'发货限制',description:'禁止承诺时效',body:'未确认承运商前，不承诺次日达。'},
  {scope:'session',type:'feedback',name:'临时偏好',description:'本轮回复',body:'仅本轮使用大写标题。'},
  {scope:'persistent',type:'project',name:'重复记录',description:'发货限制备份',body:'未确认承运商前，不承诺次日达。'},
  {scope:'persistent',type:'reference',name:'工单',description:'今天值班',body:'仅本轮临时使用工单 006。'},
  {scope:'persistent',type:'user',name:'格式',description:'回复习惯',body:'用简短中文回复。'}
]
const norm = value => value.trim().toLowerCase().replace(/\s+/g,' ')

export function shouldStoreMemory(record, stored) {
  if (record?.scope!=='persistent'||!['project','reference','feedback','user'].includes(record.type))return false
  const keys=['name','description','body']
  if(keys.some(k=>typeof record[k]!=='string'||!record[k].trim()))return false
  if(/本轮|今天|临时/.test(keys.map(k=>record[k]).join(' ')))return false
  return !stored.some(prev=>keys.some(k=>norm(prev[k])===norm(record[k])))
}

export const conversation = [
  {id:'task',label:'目标',text:'给买家回复雾松随行杯的库存和发货时间。'},
  {id:'t1',label:'历史检索',call:'find(雾松)',result:'命中相邻商品。'+catalog.map(r=>r.product+' '+r.sku).join('、')+'。旧结果包含同系列商品、颜色、包装形式与陈列建议，已用于筛选目标款。'},
  {id:'t2',label:'历史物流',call:'ship(M17)',result:'物流查询记录。'+['华南仓','西北仓','华东仓'].map(n=>n+'未确认揽收时段，请等待承运商返回预计出发时间。').join('')},
  {id:'t3',label:'最新结果',call:'stock(M17)',result:'实存 32，已锁定 9，可售 23。',unread:true}
]

// Represent a tool call and its observation as one atom, so history reduction
// cannot strand half a pair. The archive is private to this one run.
export function contextRun({budget,method,keep,filter}) {
  const stored=[]
  for(const memo of memories)if(!filter||shouldStoreMemory(memo,stored))stored.push(memo)
  const record = {id:'memory',label:'长期记忆',text:stored.map(m=>m.body).join(' ')}
  const blocks=[conversation[0],record,...conversation.slice(1)].map(b=>({...b}))
  const stash={}
  const size=b=>chars(b.text??(b.call+' → '+b.result))
  const sum=()=>blocks.reduce((s,b)=>s+size(b),0)
  const original=sum()
  if(method==='cut') {
    while(sum()>budget && blocks.length)blocks.shift()
  }
  if(method==='archive') {
    const results=blocks.filter(b=>b.result&&!b.unread)
    for(const block of results.slice(0,Math.max(0,results.length-keep))){
      if(sum()<=budget)break
      stash[block.id]=block.result
      block.result='[归档 '+block.id+']'
    }
  }
  return {stored,blocks:blocks.map(b=>({...b,size:size(b)})),stash,
    original,used:sum(),intact:['task','memory','t3'].every(id=>blocks.some(b=>b.id===id))}
}
