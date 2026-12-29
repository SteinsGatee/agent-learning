# Crew Lab · 多 Agent 协作台

[打开编辑部](https://steinsgatee.github.io/agent-learning/crew-lab/)　·　[工作流引擎](crew.mjs)　·　[检索与审校](research.mjs)　·　[并发实验](benchmark.mjs)

把几份 Markdown 或文本交给一组分析员，让他们分头找证据，再由编辑汇总、审稿人核对。最后一关由你决定。批准后得到带原文脚注的 Markdown 简报。

[![Crew Lab 工作流中三个并行角色分别提交数字、风险和行动建议。右侧列出了两份资料的订单数差异，等待人工签批。](preview.png)](https://steinsgatee.github.io/agent-learning/crew-lab/)

## 从真实经营记录开始

打开 [Shelf Pilot](https://steinsgatee.github.io/shelf-pilot/)，选一个时间窗口，点「导出简报 → Crew Lab 审校包」。在这里点「打开工作包」，三个角色将分别处理交易汇总、复核信号和跟进建议。文件只提供新任务的输入，流程从头运行并等待人工批准。可用 `node run.mjs 审校包.json` 在本机执行同一任务。

审校时，单条指标中的 £、¥、US$、$ 和 € 会按币种分别核对。识别千分位、小数和币种符号两侧的正负号，保留原始引文。只有指标描述与币种都相同、数值不同的记录才会被列为潜在冲突。含多笔金额的复核说明作为原文保留，留给审阅人核对。

如果交易汇总末行带有 Shelf Pilot 导出的 UCI Online Retail 原始署名，批准后的 Markdown 会单列数据来源、DOI 和 CC BY 4.0 许可。自有账本不会根据标题自动添加该署名。

## 先看两份对不上的数字

电商示例里，销售周报写了 **1,284 单**，仓配交接写了 **1,248 单**。点击右侧的 `D1 · L3` 和 `D2 · L1`，可以看到两份资料的原文和行号。

1. 点击「证据审校」。第一轮发现一组差异，流程自动退回修订，将两种数值移到待核区。第二轮核查剩下的摘录，等待人工决定。
2. 点击「退回修订」，勾掉不需要的摘录，填写“请核对支付日和出库日”。修订后的草稿会再次等待批准。
3. 批准后下载 Markdown。不同口径的数字仍保留在待核区，人工意见另列，正文只保留已核对来源的摘录。
4. 保存工作包，重新打开。应用重新执行检索与审校、应用退回记录、核对草稿和交付内容，并停在签批前。

电商与游戏示例都是[自编教学资料](examples.mjs)。游戏示例给测试负责人设置了两个上游角色，可以用来观察依赖如何影响启动时间和检索结果。

## 换成自己的工作流

选择左上角的「我的资料」，写下主题并导入 UTF-8 文本或 Markdown。最多 12 份文件、合计 32 万个 UTF-16 代码单元、6,000 个证据片段。标题提供上下文，围栏代码块不进入证据库。每条事实独占一行最容易核查。

- 在图上点击分析员，配置工具、检索词、资料范围、必含短语和要保留的摘录数。可以增加或删除角色，最多 6 人。
- 勾选上游角色就会建立依赖，系统拒绝循环。无依赖的角色各自在 Worker 中检索，下游读取上游摘录并用相关词继续检索。并发上限可设为 1–4。
- 试着把「风险研究员」的必含短语改成不在资料里的词。运行会停在失败节点。将它改回「延期发货」并重试，已完成角色的结果会保留。
- 在运行记录中导出 JSONL，拖到 [Trace Lens](https://steinsgatee.github.io/trace-lens/) 查看耗时。每条记录来自实际执行，节点累计耗时包含并行重叠，和总等待时间会有区别。

**网页默认在本机运行确定性工具。** 不需要账号、API 密钥或模型。浏览器只加载本站静态资源。工作包包含原始资料和人工意见，分享前请核对内容。内存中的检查点随页面关闭消失，需要继续工作时先在审阅或交付阶段保存工作包。

## 在 LangGraph.js 上做了哪些改造

这里直接使用 [LangGraph.js 1.8.2](https://github.com/langchain-ai/langgraphjs/tree/bb9e12c706d215198d4d77c400da400bc737f8e7)，固定到提交 `bb9e12c706d215198d4d77c400da400bc737f8e7`。[上游许可](https://github.com/langchain-ai/langgraphjs/blob/bb9e12c706d215198d4d77c400da400bc737f8e7/LICENSE) 为 MIT，版权归 2024 LangChain。随网页打包的第三方代码及许可见 [NOTICE.txt](NOTICE.txt)。

| 上游机制与学习材料 | Crew Lab 的实现 |
| --- | --- |
| [分支与汇合示例](https://github.com/langchain-ai/langgraphjs/blob/bb9e12c706d215198d4d77c400da400bc737f8e7/examples/how-tos/branching.ipynb) · [StateGraph 多输入边](https://github.com/langchain-ai/langgraphjs/blob/bb9e12c706d215198d4d77c400da400bc737f8e7/libs/langgraph-core/src/graph/state.ts#L1979-L2010) | 将用户编辑的依赖图编译成真实的 `StateGraph`。分析员按 ID 各写一份结果，reducer 合并互不重叠的键。编辑节点用数组边等待所有结果，按配置顺序汇编，避免并行返回次序改变稿件。 |
| [静态断点](https://github.com/langchain-ai/langgraphjs/blob/bb9e12c706d215198d4d77c400da400bc737f8e7/examples/how-tos/breakpoints.ipynb) · [状态编辑](https://github.com/langchain-ai/langgraphjs/blob/bb9e12c706d215198d4d77c400da400bc737f8e7/examples/how-tos/edit-graph-state.ipynb) · [MemorySaver](https://github.com/langchain-ai/langgraphjs/blob/bb9e12c706d215198d4d77c400da400bc737f8e7/libs/checkpoint/src/memory.ts#L106) | 在 `gate` 之前中断。审阅人决定后通过 `updateState` 写入删改或批准，再以 `invoke(null)` 恢复。退回进入修订节点、重新核查，再次等待批准。使用静态断点便于在浏览器和 Node 共用同一套代码。 |
| [Pregel 执行循环](https://github.com/langchain-ai/langgraphjs/blob/bb9e12c706d215198d4d77c400da400bc737f8e7/libs/langgraph-core/src/pregel/runner.ts#L375-L456) | 实测原版单槽并发在三分支场景中会提前返回。将并发限制放到工作线程入口，独立维护先进先出队列，原版继续负责依赖与检查点。失败时等待在途工作落定，重建本轮的汇合屏障。已成功的角色从缓存重新提交结果，只有失败或尚未运行的工具需要执行。 |

**研究工具** 使用中文单字和相邻双字、英文词及数值生成检索项。BM25 评分结合角色重点、上游证据、来源多样性和指标、风险、行动等规则。每条摘录都带源文件、行号与行内偏移。完整来源核查会对照原文，再比对同名同单位的单值记录。它只标出潜在差异，无法判断真实口径。改写后的指标名、复杂表格、多个数值混合的句子可能漏检，跨期同名数字也可能被标记。

## 运行与开发

仓库内已包含网页产物。使用任意静态服务器即可预览，例如在 agent-learning 仓库的 `docs/crew-lab/` 目录执行以下命令，再打开 [本机预览](http://127.0.0.1:8080/)。

```sh
python3 -m http.server 8080 --bind 127.0.0.1
```

需要修改引擎或重新构建网页时，使用 Node.js 22 或更新版本。

```sh
npm ci
npm test
npm run bench
npm run build
node run.mjs shop > review.crew.json
```

最后一行生成待审工作包，在网页中「打开工作包」即可审阅。换成 `game` 可生成游戏示例，也可以传入自己的编排 JSON 文件，格式与 [examples.mjs](examples.mjs) 返回的对象一致。网页入口为 [desk.mjs](desk.mjs)，[build.mjs](build.mjs) 将其和依赖打包为 `workspace.js`。发布静态站点时需保留 [worker.mjs](worker.mjs)、[research.mjs](research.mjs) 和 [第三方许可](NOTICE.txt)。

### 引擎 API

把下面的代码保存为项目目录的 `example.mjs`，执行 `node example.mjs`。

```js
import { Newsroom } from './crew.mjs';
import { storefront } from './examples.mjs';

const plan = storefront();
plan.concurrency = 2;
plan.agents[2].deps = ['a1', 'a2'];

const room = new Newsroom(plan);
await room.start();
console.log(room.status, room.next); // approval, ['gate']
console.log(room.values.draft.disputes);
console.log(room.jsonl());
```

| API | 用法 |
| --- | --- |
| `room.start()` / `room.cancel()` | 启动，或取消本轮并停止工作线程。 |
| `room.retry({a2: {required: '延期发货'}})` | 仅在失败后修改失败角色的检索条件，从已有检查点重试。 |
| `room.decide({type: 'return', remove: [], note: '复核导出日期'})` | 记录人工意见或移除指定的摘录 ID，修订后再次中断。 |
| `room.decide({type: 'approve'})` | 由调用方收到审核人的明确批准后执行。交付物在 `room.values.markdown`。 |
| `room.record()` / `await replay(record)` | 保存可移植的输入与修订记录，重放并核对内容。重放需要新的签批。 |

### 选配本机 GGUF

[本机适配器](local-ranker.mjs) 只在命令行显式传入模型路径时启用。需要本机已有模型文件以及 `node-llama-cpp` 支持的预构建运行库。示例命令中将路径替换成本机文件。

```sh
npm install --no-save --ignore-scripts node-llama-cpp@3.22.5
node run.mjs shop /path/to/model.gguf > ranked.crew.json
```

模型只从每个角色最多 7 个候选中选择一条优先引文，输出受编号枚举语法约束。程序检查该编号确实存在，再从原始资料取回整句。签批、原文校验与数值核查仍由独立节点完成。

在本机以 Qwen3-0.6B-Q8_0 运行电商示例，三个角色选出的编号分别是 `D1L4C1`、`D2L4C1` 和 `D1L6C1`。工作包保留选择，浏览器可以在不加载模型的情况下重放。更换模型或运行环境后，重新推理选中的句子可能不同。

## 可复现实验

`node benchmark.mjs` 的第一部分直接运行三节点并行汇合的上游最小例子。固定依赖版本下，`maxConcurrency=1` 返回时只完成 a1，a2、a3 仍在待办列表里。并发改为 2 或 3 时可完成全部节点并汇合。第二部分使用 Crew Lab 自己的队列，对 4,050 个生成的证据片段运行同一任务，检查草稿逐项一致。

下表为一台 Apple Silicon 机器使用 Node.js 24.24.0 的实测。每组预热一次，交替运行五次。计时从创建工作流到等待人工审核，包含启动线程、复制资料、检索和审校。

| 并发线程上限 | 五次用时，毫秒 | 中位数 |
| --- | --- | ---: |
| 1 | 202.5、170.6、207.9、215.1、214.1 | 207.9 ms |
| 3 | 115.3、154.1、135.4、167.0、110.4 | 135.4 ms |

线程启动和数据复制有开销，短任务未必受益。[20 项测试](crew.test.mjs) 覆盖实际 Worker 并发上限、跨层依赖、两项并行失败后分次修正、取消、负号与原文核验、人工退回、模型选择边界和工作包重放。
