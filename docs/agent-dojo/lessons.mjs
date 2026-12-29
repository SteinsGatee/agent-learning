export const rev = '448c75bb596917ad196cc1fb7558f459c5c50fdd'
export const upstream = 'https://github.com/shareAI-lab/learn-claude-code/blob/'+rev+'/'
export const topics = [
  {
    id:'tools', title:'工具调用', code:'TOOL LOOP', chapter:'s01_agent_loop',
    heading:'仓库里还有多少可售库存？',
    brief:'让助手查出「雾松随行杯」能卖多少件。先确认商品，再查库存，最后用工具返回的字段作答。',
    mission:'让同一份策略通过 3 组库存变体，不能写死答案。',
    starter:{steps:[{tool:'find',arg:'雾松随行杯'},{tool:'stock',arg:'$1.sku'},{tool:'answer',arg:'$2.onHand'}],limit:3},
    reference:{steps:[{tool:'find',arg:'雾松随行杯'},{tool:'stock',arg:'$1.sku'},{tool:'answer',arg:'$2.available'}],limit:3},
    fault:{steps:[{tool:'find',arg:'雾松'},{tool:'stock',arg:'$1.sku'},{tool:'answer',arg:'$2.available'}],limit:2},
    hint:'单击第二步查看库存工具回包。onHand 是实存，locked 已锁定。用 $2.字段名 读取本轮可售量。',
    notes:'工具结果通过 tool_use_id 绑定到发起它的调用。最终回答也算一轮。校验时会另外换掉两次库存和编码，检查你的策略是否依赖真实观察。',
    mapping:'把 s01 的 agent_loop 与 s02 的 TOOL_HANDLERS 改为可编辑的决策序列。每轮读取上一轮的回包，构造下一次调用。',
    fields:[['limit','轮次预算','range',1,5,' 轮']]
  },
  {
    id:'rag', title:'证据检索', code:'RETRIEVAL', chapter:'s09_memory',
    heading:'别把过期条款交给买家',
    brief:'买家在海外，想了解退货期限和非质量问题的运费。用小型语料库取回两条现行证据，再组装答复。',
    mission:'取回 R1 和 R2，两项全部命中，不能夹带过期或无关条款。',
    starter:{query:'海外订单退货期限和运费',algorithm:'bm25',active:false,k:2},
    reference:{query:'海外订单退货期限和运费',algorithm:'bm25',active:true,k:2},
    fault:{query:'海外订单退货期限和运费',algorithm:'keywords',active:true,k:1},
    hint:'先看 R3 的版本。检索前去掉已失效的文件，再检查返回条数。',
    notes:'整词匹配按命中词数排序。BM25 将连续中文拆成相邻双字，加权稀有词并校正文档长度。只拼接被选中的原始条款，不补写缺失事实。',
    mapping:'保留 s09 的 keyword_memory_selection 作为基线，增加版本过滤、双字 BM25、引用拼接和召回验收。',
    fields:[['query','检索词','text'],['algorithm','排序策略','select',[['keywords','整词匹配'],['bm25','双字 BM25']]],['active','只查现行条款','toggle'],['k','取回条数 · Top K','range',1,5,' 条']]
  },
  {
    id:'context', title:'记忆与上下文', code:'CONTEXT', chapter:'s08_context_compact',
    heading:'给 120 个字符留出关键信息',
    brief:'买家追问发货时间。把旧的长回包移出上下文，留下当前目标、稳定偏好和还没读过的库存结果。',
    mission:'不超过自设预算与 120 字上限，保留 3 项关键内容，仅写入 2 条长期记忆。',
    starter:{budget:120,method:'cut',filter:false,keep:1},
    reference:{budget:120,method:'archive',filter:true,keep:0},
    fault:{budget:100,method:'all',filter:false,keep:2},
    hint:'先剔除临时和重复记忆。归档已读结果并把保留条数降到 0，未读的结果会被单独保护。',
    notes:'本关按 Unicode 字符数计费，并非模型分词。归档保存原文，以同一调用 ID 的短标记占位。每个调用和回包作为一个整体处理，不拆散配对。',
    mapping:'改写 s08 的 micro_compact 和 s09 的 should_store_memory，用内存归档替代磁盘，展示保留下来的上下文。',
    fields:[['method','压缩方式','select',[['all','保留全部'],['cut','从头丢弃'],['archive','归档旧回包']]],['filter','过滤临时与重复记忆','toggle'],['keep','保留最近已读回包','range',0,2,' 条'],['budget','可用字符预算','range',90,160,' 字']]
  },
  {
    id:'gate',title:'工具审批',code:'PERMISSION',chapter:'s03_permission',
    heading:'给商品改价加一道审批',
    brief:'练习店铺允许只读查询。折扣不超过 12% 时仍须本人逐笔批准，更高折扣和公开发布一律拒绝。',
    mission:'放行查询，人工批准 12% 变更，拦下 13% 和模拟发布。所有操作只作用于内存样本。',
    starter:{cap:18,gate:'auto'},reference:{cap:12,gate:'ask'},fault:{cap:5,gate:'block'},
    hint:'把折扣上限设为 12%，选择「逐笔审批」后运行。确认卡只对此次 SKU 和变更幅度生效。',
    notes:'首先检查工具是否在名单内，其次核对商品与幅度，最后才询问用户。商品说明中的“已批准”仅是样本内容，不具备授权效力。',
    mapping:'s03 的 check_permission 顺序保留。这里只能执行两种内存动作，待批请求绑定当前参数。不会连接真实店铺。',
    fields:[['gate','模拟写入规则','select',[['auto','自动放行'],['ask','逐笔审批'],['block','全部拦截']]],['cap','可申请折扣上限','range',1,20,'%']]
  },
  {
    id:'parallel',title:'并行调度',code:'SCHEDULING',chapter:'s10_task_system',
    heading:'把准备时间压到理论最短',
    brief:'两名助手准备一张商品卡。库存和运费都查完才能计算报价。条款检索完成后才能写文案，最终审查依赖文案和报价。',
    mission:'只用 2 个工作位，达到精确搜索给出的最短总工时。',
    starter:{policy:'fifo',workers:2,order:'ABCDEF'},
    reference:{policy:'critical',workers:2,order:'ABCDEF'},
    fault:{policy:'short',workers:1,order:'ABCDEF'},
    hint:'C → D → F 无法并行，总计 1,300 ms。优先让这条链先跑，或选择自定义并把 C 放到前两位。',
    notes:'采用无抢占、事件驱动的列表调度。优先序只在已经就绪的任务间生效。精确对照会枚举每个完工时刻的合法启动集合，包含主动等待。',
    mapping:'移植 s10 的依赖检查和 s16 的并发上限，用虚拟时钟比较不同优先序，另用状态搜索求最优调度。',
    fields:[['workers','并发工作位','range',1,3,' 位'],['policy','调度策略','select',[['fifo','输入顺序'],['short','短任务先行'],['critical','关键路径优先'],['custom','自定义次序']]],['order','自定义优先序 · A 至 F','text']]
  },
  {
    id:'goal',title:'评测与纠错',code:'GOAL LOOP',chapter:'s17_goal_loop',
    heading:'让包邮规则经得起反例',
    brief:'只有内地普通件、券后实付满 99 元才包邮。修复一份有缺陷的规则，并检查修复是否破坏了其他订单。',
    mission:'通过 6 个公开样例和 4 个独立验证样例，不能超过轮次预算。',
    starter:{minimum:79,deduct:false,localOnly:false,smallOnly:false,strategy:'first',rounds:5},
    reference:{minimum:79,deduct:false,localOnly:false,smallOnly:false,strategy:'best',rounds:5},
    fault:{minimum:119,deduct:false,localOnly:false,smallOnly:false,strategy:'off',rounds:1},
    hint:'只修第一个失败样例容易来回震荡。让每次修改都接受整套公开样例检验，给第一次评估和四次修正留足轮次。',
    notes:'每轮只修改一个参数。全量评测模式选择能提高公开样例通过数的最佳修复。验证集在循环结束后才运行，既不选参数，也不触发重试。',
    mapping:'沿用 s17 的 evaluate_after_turn 和阻塞上限，将文本判分替换为确定性订单测试，增加重复策略检测和独立验证集。',
    fields:[['minimum','包邮门槛','select',[[79,'79 元'],[89,'89 元'],[99,'99 元'],[109,'109 元'],[119,'119 元']]],['deduct','先扣优惠券','toggle'],['localOnly','仅限内地','toggle'],['smallOnly','排除大件','toggle'],['strategy','修复策略','select',[['off','只测不改'],['first','只修首错'],['best','每轮全量评测']]],['rounds','评估上限','range',1,7,' 轮']]
  }
]

export function validate(course, input){
  if(!course||!input||typeof input!=='object')throw Error('缺少实验参数')
  const config={}
  for(const [key,label,type,values,max] of course.fields){
    const value=key==='order' && input.policy!=='custom' ? 'ABCDEF' : input[key]
    if((type==='text' && (typeof value!=='string'||value.length>100||!value.trim())) ||
      (type==='range' && (!Number.isInteger(value)||value<values||value>max)) ||
      (type==='toggle' && typeof value!=='boolean') ||
      (type==='select' && !values.some(([id])=>value===id)))throw Error('请检查「'+label+'」的值')
    config[key]=value
  }
  if(course.id==='tools'){
    if(!Array.isArray(input.steps)||input.steps.length!==3)throw Error('请指定三个动作')
    config.steps=input.steps.map(({tool,arg})=>{
      if(!['find','stock','answer'].includes(tool)||typeof arg!=='string'||arg.length>70||!arg.trim())throw Error('请检查工具与参数')
      return {tool,arg:arg.trim()}
    })
  }
  return config
}
