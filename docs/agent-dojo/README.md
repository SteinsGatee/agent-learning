# Agent Dojo · 智能体实训场

**[打开六个实验](https://steinsgatee.github.io/agent-learning/agent-dojo/)**　·　**[小模型实测](https://steinsgatee.github.io/agent-learning/agent-dojo/clinic.html)**　·　[Agent 学习手册](https://steinsgatee.github.io/agent-learning/)　·　[Trace Lens 时间线](https://steinsgatee.github.io/trace-lens/)

仓库里有 32 件商品，为什么只能卖 23 件？在第一个实验里，你要找出工具已经返回、助手却没有使用的那一列。改一行参数，运行同一份策略，再看它换了商品编号和库存之后还能不能答对。

[![Agent Dojo 的工具循环实验，展示调查目录、库存查询、回答和三组样例的验收结果。](preview.png)](https://steinsgatee.github.io/agent-learning/agent-dojo/#tools)

这是基于 [shareAI Lab 的开源教学项目 learn-claude-code](https://github.com/shareAI-lab/learn-claude-code) 改编的独立课程。上游是社区编写的智能体工程教程，与 Anthropic 的 Claude Code 产品源码无关。

## 三分钟跑完第一关

1. 在 [工具调用](https://steinsgatee.github.io/agent-learning/agent-dojo/#tools) 中点「读取库存」，再点「查看回包」。观察 `onHand`、`locked` 和 `available`。
2. 第三行填入 `23` 后运行。它能回答当前样本，换一组库存就会出错。再用 `$2.available` 引用第二次观察，检查三组验收结果。
3. 点「故障示例」。把轮次预算调到 3 能解决所有问题吗？检查第一个工具到底找到了几件商品。
4. 在「验收依据」展开完整消息往返，按 `tool_use_id` 对照每次调用和回包。

**运行实验**支持 Ctrl + Enter 或 ⌘ + Enter。选中轨迹后用上下键换步骤。每关都可以查看实验材料、载入参考参数、制造故障，再从复盘记录恢复之前的策略。

## 选工具练习 · 小模型实测

[先答一道经营问题](https://steinsgatee.github.io/agent-learning/agent-dojo/clinic.html)。这是独立于六关的练习，回放 [Shelf Pilot](https://steinsgatee.github.io/shelf-pilot/) 的本机实测记录。浏览器不下载或运行模型。

1. 从十个工具里选一个。也可以先猜四个模型能选对几个。键盘用 1 至 9 和 0 选工具，回车提交。
2. 揭晓后比较自己的选择、四个 GGUF 模型的原始结果、单题耗时和修复前后的规则。两版规则都不调用模型。
3. 用题号切题，或筛选「模型分歧」「模型全错」「规则改对」「初次错题」。重做不会覆盖首次成绩，记录只留在当前页，刷新后清空。

「命中」只检查工具名称是否与标注一致。即使选对工具，日期、商品、计算和最终回答仍可能有误。题目用于开发与回归，结果不代表未见问题上的泛化表现。延时受本机设备和实测环境影响。

| 本地 GGUF | 量化 | 命中 | 单题延时中位数 |
| --- | --- | ---: | ---: |
| Qwen3 0.6B | Q8_0 | 23 / 32 | 489 ms |
| Qwen2.5 1.5B | Q4_K_M | 25 / 32 | 616.5 ms |
| Granite 3.3 2B | Q4_K_M | 27 / 32 | 2,047 ms |
| SmolLM2 360M | Q8_0 | 3 / 32 | 681 ms |

四个模型各运行 32 题，共 128 次工具选择，页面展示业务规则干预前的原始结果。第 15 题和第 31 题四个模型都没有命中。揭晓页中的读题提示由课程编写者提供。

另用 Shelf Pilot 的默认公开账本，分别运行 [修复前的 interpretOps（c61b03c）](https://github.com/SteinsGatee/shelf-pilot/blob/c61b03c/ops-language.mjs) 和 [修复后的 interpretOps](https://github.com/SteinsGatee/shelf-pilot/blob/main/ops-language.mjs)。不传对话上下文，不指定日期与市场，缺字段及不支持的意图归入「需要补充」。同一批开发题命中数从 25 / 32 变为 32 / 32。

[查看原始记录](route-data.mjs) · [查看 Shelf Pilot 实测脚本](https://github.com/SteinsGatee/shelf-pilot/blob/main/model-bench.mjs) · 运行 `node --test clinic.test.mjs` 核对题集和汇总。

## 学习路线

| 实验 | 亲手做什么 | 通过条件 |
| --- | --- | --- |
| [01 工具调用](https://steinsgatee.github.io/agent-learning/agent-dojo/#tools) | 指定工具、引用回包、限制循环轮次 | 同一策略通过三组目录与库存变体 |
| [02 证据检索](https://steinsgatee.github.io/agent-learning/agent-dojo/#rag) | 调整分词、排序、版本筛选和 Top K，查看带出处的条款 | 只引用两条现行证据，期限和运费缺一不可 |
| [03 记忆与上下文](https://steinsgatee.github.io/agent-learning/agent-dojo/#context) | 过滤临时和重复偏好，按调用归档旧回包 | 120 字内保留用户目标、两项持久偏好和最新未读结果 |
| [04 工具审批](https://steinsgatee.github.io/agent-learning/agent-dojo/#gate) | 设定折扣上限，批准或拒绝具体请求 | 允许只读、人工批准 12% 变更、规则拒绝 13% 和发布 |
| [05 并行调度](https://steinsgatee.github.io/agent-learning/agent-dojo/#parallel) | 修改工作位、调度策略、自定义六项任务优先序 | 两个工作位内达到精确搜索得到的最优完成时间 |
| [06 评测与纠错](https://steinsgatee.github.io/agent-learning/agent-dojo/#goal) | 让错误的包邮规则在反例反馈下逐轮修正 | 预算内通过 6 个公开订单和 4 个独立验证订单 |

## 从上游代码到浏览器实验

固定上游版本为 [448c75b，2026-11-15](https://github.com/shareAI-lab/learn-claude-code/commit/448c75bb596917ad196cc1fb7558f459c5c50fdd)。下表链接指向这次提交的具体实现。

| 上游机制 | 这里如何改造 |
| --- | --- |
| [s01 · agent_loop](https://github.com/shareAI-lab/learn-claude-code/blob/448c75bb596917ad196cc1fb7558f459c5c50fdd/s01_agent_loop/code.py#L96-L124) 与 [s02 · TOOL_HANDLERS](https://github.com/shareAI-lab/learn-claude-code/blob/448c75bb596917ad196cc1fb7558f459c5c50fdd/s02_tool_use/code.py#L153-L187) | [runtime.mjs](runtime.mjs) 将 Python 循环移植为同步 JavaScript `agentLoop`。保留按轮追加消息、批量回包和调用 ID。用可编辑的决策适配器和内存商品工具替换模型服务与系统操作。 |
| [s03 · check_permission](https://github.com/shareAI-lab/learn-claude-code/blob/448c75bb596917ad196cc1fb7558f459c5c50fdd/s03_permission/code.py#L177-L216) | [control.mjs](control.mjs) 先检查工具与目标范围，再按幅度决定拒绝、等待审批或模拟放行。只在练习内写入一份临时日志。换 SKU、折扣或规则都会让旧决定失效。 |
| [s08 · micro_compact](https://github.com/shareAI-lab/learn-claude-code/blob/448c75bb596917ad196cc1fb7558f459c5c50fdd/s08_context_compact/code.py#L421-L445) 与 [s09 · should_store_memory](https://github.com/shareAI-lab/learn-claude-code/blob/448c75bb596917ad196cc1fb7558f459c5c50fdd/s09_memory/code.py#L114-L145) | [runtime.mjs](runtime.mjs) 将请求与回包表示成不可拆的记录，保护最新未读结果。归档保存在本次运行内存中。保留持久性、类型及去重判断，临时标志改为中文。 |
| [s09 · keyword_memory_selection](https://github.com/shareAI-lab/learn-claude-code/blob/448c75bb596917ad196cc1fb7558f459c5c50fdd/s09_memory/code.py#L271-L286) | 按目录命中词数排序的分支作为基线，对齐文档标题与描述，新增中文双字 BM25、版本过滤、引用拼接与验收。 |
| [s10 · update_dependencies](https://github.com/shareAI-lab/learn-claude-code/blob/448c75bb596917ad196cc1fb7558f459c5c50fdd/s10_task_system/code.py#L133-L178)、[s10 · claim_task](https://github.com/shareAI-lab/learn-claude-code/blob/448c75bb596917ad196cc1fb7558f459c5c50fdd/s10_task_system/code.py#L225-L253) 和 [s16 · parallel](https://github.com/shareAI-lab/learn-claude-code/blob/448c75bb596917ad196cc1fb7558f459c5c50fdd/s16_workflow_runtime/code.py#L469-L526) | [control.mjs](control.mjs) 保留依赖环检查、就绪条件和并发上限。把工作位改为离散事件模拟器，另用精确搜索验证，允许有任务待做时主动留空工作位。 |
| [s17 · evaluate_after_turn](https://github.com/shareAI-lab/learn-claude-code/blob/448c75bb596917ad196cc1fb7558f459c5c50fdd/s17_goal_loop/code.py#L352-L417) | [control.mjs](control.mjs) 用可计算的订单断言替代文本评测器。每轮最多修改一个参数，加入状态重复检测与独立验证集，保留停止原因。 |

课程说明和参考策略在 [lessons.mjs](lessons.mjs)。[engine.mjs](engine.mjs) 负责统一执行结果与轨迹。[records.mjs](records.mjs) 会检查导入参数，重跑记录并核对通过状态和指标。

## 本地复现

网页仅使用原生 ES 模块、SVG 和内置示例，无需 API Key、安装依赖或构建。下载 agent-learning 仓库后，在仓库的 `docs/agent-dojo/` 目录启动静态服务，打开 [本地实训场](http://127.0.0.1:8080/)。

```sh
python3 -m http.server 8080 --bind 127.0.0.1
```

Node.js 22 及以上可直接执行下列命令。

```sh
node --test engine.test.mjs
node run.mjs
node run.mjs --bench
node run.mjs agent-dojo.json
```

最后一条读取你从网页导出的课程 JSON。CLI 会逐条重新计算，参数格式错误或结果不符时以非零状态退出。实验本身未通过也能正常复盘。

### 写自己的回合

把示例保存为同目录的 `example.mjs`，用 `node example.mjs` 运行。这里用一个纯函数充当决策器，第二轮读取第一轮工具算出的结果。

```js
import {agentLoop} from './runtime.mjs'

const result = agentLoop({
  prompt: '32 件库存，锁定 9 件，还能卖多少？',
  limit: 2,
  handlers: new Map([['available', ({stock, locked}) => stock - locked]]),
  decide(messages) {
    if (messages.length === 1) {
      return [{type:'tool_use', id:'t1', name:'available', input:{stock:32, locked:9}}]
    }
    const report = messages.at(-1).content[0]
    return [{type:'text', text:report.content}]
  }
})
console.log(result.stop, result.answer) // answer 23
```

`agentLoop` 要求同步的 `decide(messages)` 返回内容块数组。仅执行注册在 Map 中的工具，工具错误作为带 ID 的观察返回给下一轮。空内容、重复 ID 或无效预算会中止。未返回工具请求时结束，预算用完时返回 `limit`。

## 定量对照

运行 [bench.mjs](bench.mjs) 中的实验用 `node run.mjs --bench`。以下数字来自内置小样本，时间按题目的虚拟工作量计算，衡量策略行为。它们没有测量线上模型的速度或准确性。

| 实验 | 基线 | 变化 | 实测 |
| --- | --- | --- | --- |
| 检索 | 上游关键词分支的等价移植 | 双字 BM25，固定 5 份现行文档及 Top 2 | 十种问法同时取回两条证据的次数从 6 次变为 8 次 |
| 上下文 | 过滤记忆后完整保留 | 归档已读结果 | 从 251 字降到 111 字，三项关键内容均保留。直接从头删到 31 字会丢掉目标和偏好。 |
| 调度 | 两工作位按输入顺序 | 优先剩余关键路径 | 1,500 → 1,300 模拟毫秒。枚举 720 个列表优先序，480 个达到最优，240 个用时更长。 |
| 纠错 | 只修首个失败项 | 比较所有单参数修改，选公开集得分最高的改法 | 首错策略第 2 轮重访旧状态。全量评测第 5 轮通过全部 6 例，其后独立验证 4 / 4。 |

**一个反例。** 输入「退货 期限 运费」时，整词排序恰好把两份海外文件都排在前面。BM25 选中 R2 和境内文件 R4，因为问法漏了地区。可以把「海外订单」补回去，检查哪些词改变了排序。

调度的最优值由独立搜索给出。每次任务结束时枚举合法开工集合，依赖已满足且有空位才能启动任务。以已完成任务集合和各任务剩余时间记忆化求解，包含允许部分工作位等待的分支。精确搜索限制为 8 个任务、4 个工作位。

## 导出与边界

- **导出课程**保存大纲、初始参数、故障样例、参考策略和已完成的实验记录。浏览器每关最多保留 8 次运行，至少留一份曾通过的结果。待审批请求不会计分。选择「复盘记录 → 恢复课程」可先验证再替换本机记录。
- **执行轨迹 → JSONL** 导出当前展示的实验。用 [Trace Lens](https://steinsgatee.github.io/trace-lens/) 打开，检查 `name`、`start_ms`、`duration_ms` 和 `status`。时间是确定性模拟值，`simulated` 为真。并行任务的开始时间可以重叠。详情会保留练习输入，分享前请检查。
- 页面不访问店铺账户、不调用模型、不运行 Shell 或任意脚本。示例工具只操作内存。审批决定用于演示与复盘，不能代替生产系统的身份和授权验证。字符数以 Unicode 码点计，不能当作实际模型 token 计费。

## 上游许可

改编自 [shareAI-lab/learn-claude-code](https://github.com/shareAI-lab/learn-claude-code)，Copyright (c) 2024 shareAI Lab。上游 [MIT License](https://github.com/shareAI-lab/learn-claude-code/blob/448c75bb596917ad196cc1fb7558f459c5c50fdd/LICENSE) 全文和版权声明保存在 [THIRD_PARTY_NOTICES.txt](THIRD_PARTY_NOTICES.txt)。本项目另写了中文练习、内存工具、示例数据、调度验证、绘图和课程界面。
