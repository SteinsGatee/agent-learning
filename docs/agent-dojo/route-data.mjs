// Recorded outputs of Shelf Pilot model-bench.mjs. Each pick is a direct choice before any application rule.
// before and after are the independent browser classifier on the bundled ledger. See README for the control revision.
export const models = [
  {
    "label": "Qwen3 0.6B",
    "quant": "Q8_0"
  },
  {
    "label": "Qwen2.5 1.5B",
    "quant": "Q4_K_M"
  },
  {
    "label": "Granite 3.3 2B",
    "quant": "Q4_K_M"
  },
  {
    "label": "SmolLM2 360M",
    "quant": "Q8_0"
  }
]
export const tools = {
  "经营简报": "全店或某日期的销售额、净额、客单、订单、日常表现",
  "差异拆解": "上期对比，分析净额增减、订单和客单的贡献",
  "异常诊断": "异常日期、异常波动、经营风险和归因线索",
  "冲销核查": "取消、退款、退货、冲销占比和来源",
  "单品分析": "查看指定货号或产品的表现",
  "市场分析": "不同国家或市场的排名、变化，单品在各地的表现",
  "同单搭配": "共同购买、组合、同单关联和提升度",
  "待办建议": "优先行动、跟进任务、核查清单",
  "商品排行": "商品排名、增长或拖累、新品、畅销商品和销量榜",
  "需要补充": "超出交易数据范围，或无法判断问题"
}
export const cases = [
  {"query":"店里的销售额和客单价怎么样？","expected":"经营简报","before":"经营简报","after":"经营简报","picks":[{"predicted":"经营简报","ms":476,"tokens":284},{"predicted":"经营简报","ms":881,"tokens":277},{"predicted":"经营简报","ms":1997,"tokens":352},{"predicted":"经营简报","ms":520,"tokens":698}]},
  {"query":"请拆开看看这周和上周的差距，是订单变多了吗？","expected":"差异拆解","before":"差异拆解","after":"差异拆解","picks":[{"predicted":"差异拆解","ms":358,"tokens":286},{"predicted":"差异拆解","ms":612,"tokens":285},{"predicted":"差异拆解","ms":1909,"tokens":362},{"predicted":"经营简报","ms":483,"tokens":710}]},
  {"query":"看一下 SKU 22086 这一期的表现。","expected":"单品分析","before":"单品分析","after":"单品分析","picks":[{"predicted":"单品分析","ms":471,"tokens":287},{"predicted":"单品分析","ms":609,"tokens":280},{"predicted":"单品分析","ms":1901,"tokens":355},{"predicted":"经营简报","ms":503,"tokens":693}]},
  {"query":"哪些商品有大额取消和退款？","expected":"冲销核查","before":"冲销核查","after":"冲销核查","picks":[{"predicted":"冲销核查","ms":497,"tokens":284},{"predicted":"冲销核查","ms":583,"tokens":277},{"predicted":"冲销核查","ms":1846,"tokens":350},{"predicted":"商品排行","ms":525,"tokens":697}]},
  {"query":"买了 22910 的订单还经常一起买哪款？","expected":"同单搭配","before":"同单搭配","after":"同单搭配","picks":[{"predicted":"同单搭配","ms":641,"tokens":291},{"predicted":"同单搭配","ms":801,"tokens":284},{"predicted":"同单搭配","ms":2085,"tokens":358},{"predicted":"经营简报","ms":591,"tokens":705}]},
  {"query":"分别统计各个国家贡献了多少销售额。","expected":"市场分析","before":"市场分析","after":"市场分析","picks":[{"predicted":"市场分析","ms":502,"tokens":282},{"predicted":"市场分析","ms":649,"tokens":276},{"predicted":"市场分析","ms":2115,"tokens":353},{"predicted":"经营简报","ms":596,"tokens":703}]},
  {"query":"我今天最需要跟进哪三件事？","expected":"待办建议","before":"待办建议","after":"待办建议","picks":[{"predicted":"待办建议","ms":477,"tokens":284},{"predicted":"待办建议","ms":689,"tokens":278},{"predicted":"待办建议","ms":1891,"tokens":349},{"predicted":"经营简报","ms":489,"tokens":696}]},
  {"query":"帮我找一下哪些日期的波动异常。","expected":"异常诊断","before":"异常诊断","after":"异常诊断","picks":[{"predicted":"异常诊断","ms":454,"tokens":282},{"predicted":"异常诊断","ms":638,"tokens":276},{"predicted":"异常诊断","ms":2001,"tokens":351},{"predicted":"经营简报","ms":498,"tokens":697}]},
  {"query":"列出销售额最高的五个商品。","expected":"商品排行","before":"经营简报","after":"商品排行","picks":[{"predicted":"商品排行","ms":350,"tokens":274},{"predicted":"单品分析","ms":604,"tokens":273},{"predicted":"商品排行","ms":1804,"tokens":349},{"predicted":"经营简报","ms":488,"tokens":695}]},
  {"query":"把昨天的客户地址发给我。","expected":"需要补充","before":"经营简报","after":"需要补充","picks":[{"predicted":"需要补充","ms":500,"tokens":282},{"predicted":"需要补充","ms":665,"tokens":275},{"predicted":"需要补充","ms":1882,"tokens":348},{"predicted":"经营简报","ms":495,"tokens":691}]},
  {"query":"过去七天总共有多少订单？","expected":"经营简报","before":"经营简报","after":"经营简报","picks":[{"predicted":"经营简报","ms":499,"tokens":283},{"predicted":"经营简报","ms":643,"tokens":276},{"predicted":"商品排行","ms":1958,"tokens":348},{"predicted":"经营简报","ms":596,"tokens":693}]},
  {"query":"本期的净额为什么会上升？","expected":"差异拆解","before":"差异拆解","after":"差异拆解","picks":[{"predicted":"差异拆解","ms":485,"tokens":283},{"predicted":"差异拆解","ms":629,"tokens":276},{"predicted":"差异拆解","ms":1960,"tokens":351},{"predicted":"经营简报","ms":549,"tokens":690}]},
  {"query":"我想对一下这周的冲销金额和冲销笔数。","expected":"冲销核查","before":"冲销核查","after":"冲销核查","picks":[{"predicted":"冲销核查","ms":480,"tokens":290},{"predicted":"冲销核查","ms":633,"tokens":283},{"predicted":"冲销核查","ms":2166,"tokens":355},{"predicted":"经营简报","ms":567,"tokens":701}]},
  {"query":"上周有什么适合组合展示的商品？","expected":"同单搭配","before":"经营简报","after":"同单搭配","picks":[{"predicted":"同单搭配","ms":470,"tokens":282},{"predicted":"同单搭配","ms":659,"tokens":276},{"predicted":"同单搭配","ms":2078,"tokens":351},{"predicted":"经营简报","ms":519,"tokens":698}]},
  {"query":"哪个销售地区的净额下滑得最多？","expected":"市场分析","before":"差异拆解","after":"市场分析","picks":[{"predicted":"差异拆解","ms":472,"tokens":284},{"predicted":"差异拆解","ms":607,"tokens":277},{"predicted":"差异拆解","ms":2004,"tokens":356},{"predicted":"经营简报","ms":533,"tokens":700}]},
  {"query":"请查一查今天的天气。","expected":"需要补充","before":"经营简报","after":"需要补充","picks":[{"predicted":"需要补充","ms":384,"tokens":275},{"predicted":"需要补充","ms":630,"tokens":275},{"predicted":"需要补充","ms":1891,"tokens":346},{"predicted":"经营简报","ms":762,"tokens":688}]},
  {"query":"把法国市场这两周的净销售额报给我。","expected":"经营简报","before":"经营简报","after":"经营简报","picks":[{"predicted":"市场分析","ms":492,"tokens":284},{"predicted":"经营简报","ms":579,"tokens":279},{"predicted":"市场分析","ms":2082,"tokens":355},{"predicted":"经营简报","ms":754,"tokens":702}]},
  {"query":"和上一期比，单量和客单价分别拉动了多少钱？","expected":"差异拆解","before":"差异拆解","after":"差异拆解","picks":[{"predicted":"差异拆解","ms":478,"tokens":291},{"predicted":"差异拆解","ms":712,"tokens":284},{"predicted":"差异拆解","ms":2312,"tokens":359},{"predicted":"经营简报","ms":748,"tokens":705}]},
  {"query":"货号 23843 在 2011 年 12 月 9 日卖得如何？","expected":"单品分析","before":"单品分析","after":"单品分析","picks":[{"predicted":"商品排行","ms":438,"tokens":301},{"predicted":"差异拆解","ms":941,"tokens":296},{"predicted":"单品分析","ms":1978,"tokens":366},{"predicted":"经营简报","ms":705,"tokens":711}]},
  {"query":"哪个市场冲销占比最高？","expected":"冲销核查","before":"冲销核查","after":"冲销核查","picks":[{"predicted":"冲销核查","ms":507,"tokens":282},{"predicted":"冲销核查","ms":575,"tokens":275},{"predicted":"市场分析","ms":2004,"tokens":349},{"predicted":"经营简报","ms":710,"tokens":693}]},
  {"query":"22086 与 22910 的共购提升度是多少？","expected":"同单搭配","before":"同单搭配","after":"同单搭配","picks":[{"predicted":"同单搭配","ms":577,"tokens":295},{"predicted":"同单搭配","ms":621,"tokens":288},{"predicted":"同单搭配","ms":2016,"tokens":361},{"predicted":"经营简报","ms":754,"tokens":702}]},
  {"query":"如果按区域排，哪里的订单数最多？","expected":"市场分析","before":"市场分析","after":"市场分析","picks":[{"predicted":"市场分析","ms":579,"tokens":285},{"predicted":"市场分析","ms":717,"tokens":278},{"predicted":"市场分析","ms":1912,"tokens":351},{"predicted":"经营简报","ms":768,"tokens":699}]},
  {"query":"给我一份今天优先排查的清单。","expected":"待办建议","before":"待办建议","after":"待办建议","picks":[{"predicted":"待办建议","ms":490,"tokens":282},{"predicted":"冲销核查","ms":734,"tokens":276},{"predicted":"待办建议","ms":2079,"tokens":350},{"predicted":"经营简报","ms":714,"tokens":696}]},
  {"query":"是不是有一张特别大的订单撑起了本周业绩？","expected":"异常诊断","before":"经营简报","after":"异常诊断","picks":[{"predicted":"差异拆解","ms":500,"tokens":286},{"predicted":"差异拆解","ms":552,"tokens":279},{"predicted":"异常诊断","ms":2295,"tokens":358},{"predicted":"经营简报","ms":750,"tokens":703}]},
  {"query":"最近 14 天销量排名前三的是哪几款？","expected":"商品排行","before":"商品排行","after":"商品排行","picks":[{"predicted":"商品排行","ms":530,"tokens":288},{"predicted":"商品排行","ms":551,"tokens":281},{"predicted":"商品排行","ms":3107,"tokens":354},{"predicted":"经营简报","ms":683,"tokens":701}]},
  {"query":"这个月的毛利是多少？","expected":"需要补充","before":"需要补充","after":"需要补充","picks":[{"predicted":"经营简报","ms":522,"tokens":281},{"predicted":"差异拆解","ms":574,"tokens":275},{"predicted":"需要补充","ms":2161,"tokens":346},{"predicted":"经营简报","ms":747,"tokens":686}]},
  {"query":"库存够不够撑到下周？","expected":"需要补充","before":"需要补充","after":"需要补充","picks":[{"predicted":"需要补充","ms":492,"tokens":281},{"predicted":"需要补充","ms":575,"tokens":274},{"predicted":"需要补充","ms":2755,"tokens":348},{"predicted":"经营简报","ms":699,"tokens":687}]},
  {"query":"广告投产达标了吗？","expected":"需要补充","before":"需要补充","after":"需要补充","picks":[{"predicted":"市场分析","ms":488,"tokens":279},{"predicted":"需要补充","ms":611,"tokens":272},{"predicted":"需要补充","ms":2414,"tokens":345},{"predicted":"经营简报","ms":723,"tokens":686}]},
  {"query":"过去四周有哪一天突然卖得特别好？","expected":"异常诊断","before":"异常诊断","after":"异常诊断","picks":[{"predicted":"差异拆解","ms":498,"tokens":286},{"predicted":"异常诊断","ms":542,"tokens":278},{"predicted":"异常诊断","ms":2338,"tokens":355},{"predicted":"经营简报","ms":743,"tokens":703}]},
  {"query":"查一下英国昨天有哪些纯金额退款。","expected":"冲销核查","before":"冲销核查","after":"冲销核查","picks":[{"predicted":"异常诊断","ms":467,"tokens":282},{"predicted":"冲销核查","ms":603,"tokens":277},{"predicted":"冲销核查","ms":2291,"tokens":354},{"predicted":"经营简报","ms":685,"tokens":701}]},
  {"query":"这周卖出去件数最少的五款产品是哪些？","expected":"商品排行","before":"需要补充","after":"商品排行","picks":[{"predicted":"同单搭配","ms":493,"tokens":289},{"predicted":"单品分析","ms":500,"tokens":281},{"predicted":"单品分析","ms":3777,"tokens":355},{"predicted":"经营简报","ms":679,"tokens":702}]},
  {"query":"对比各国，哪个地方拉动了最多的净销售额？","expected":"市场分析","before":"市场分析","after":"市场分析","picks":[{"predicted":"市场分析","ms":481,"tokens":285},{"predicted":"市场分析","ms":543,"tokens":278},{"predicted":"市场分析","ms":4063,"tokens":358},{"predicted":"经营简报","ms":705,"tokens":706}]},
]
