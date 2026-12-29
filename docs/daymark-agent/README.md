# Daymark · 个人工作助理

**[打开工作台](https://steinsgatee.github.io/agent-learning/daymark-agent/)**　·　[试用记忆样例](demo-history.jsonl)　·　[上游对照实验](compare-upstream.py)

有一份会议纪要，两场不能动的会议，还有五件今天想做完的事。Daymark 能从笔记找到带行号的原文，把待办提出来让你核对，再把它们安排进可用时段。临时增加一项任务时，可以先看哪些安排会被挤出。

![Daymark 的沿岸书展示例，左侧为当天时间线，右侧为工作助理和可追溯的笔记](preview.png)

## 用示例试一次

1. 点「海报印刷需要什么格式？」打开第一段引用，核对原文里的 A2、3 mm 和 CMYK。追问「展开这条上下文」会读到附近的段落。
2. 输入「安排 45 分钟整理图片 #重要」。新任务只产生草稿，能看到建议时段和可能被挤出的其他工作。点「审阅草稿」再决定是否加入。
3. 锁定想保留的时段，选择「重新排程」。午休、会议、已完成和锁定时段都会保留。排不下时会说明是截止时间已过、连续空档不足，还是其他任务优先。
4. 点「导出日历」，核对标题和时间后下载 ICS。完成任务后可到「复盘」写下记录并导出 Markdown。

在手机上用「助理」标签，桌面上可按 **⌘ K** 或 **Ctrl K**。支持键盘操作及系统减弱动画设置。

## 放入自己的笔记

切换到「我的空间」，在资料库写笔记或选择 Markdown、TXT、nanobot 记忆和会话文件。下列文本可以直接粘进笔记。

```md
# 书展工作室
海报印刷用 A2，出血 3 mm，交付 CMYK 的 PDF 文件。
- [ ] 16:00 前 核对印刷文件 45分钟 #重要
- [ ] 明天 10:00–10:30 跟印厂对样
TODO: 整理照片 1小时
- [x] 已联系场地
```

- 未勾选项和行首 TODO / 待办 / 任务会成为候选，已完成项和围栏代码块跳过。每项一行，未写时长按 30 分钟预估。
- 单个时间表示锁定起点，带「前」「截止」表示截止时间。时间范围表示会议。相对日期按屏幕所选日解析，也可写 `2027-01-05 17:00 前`。
- 支持 `2027年1月6日 下午2:00–3:30 方案会` 和 `明天 10点15分 写稿 1小时30分钟`。只写月日时，取从所选日开始最近的一次，例如 12 月底输入「1月5日」会排到次年。批量加入时会逐日检查新增冲突，调整勾选后重新检查。
- 审阅时逐项选择或编辑。已确认的来源行不会重复入账。移除资料会解除原文引用，保留确认过的任务。
- 可直接导入 [Shelf Pilot](https://github.com/SteinsGatee/shelf-pilot) 的 Markdown 运营待办，回到原文核对行动理由。单份文件最多 1 MB、正文 18 万字，资料正文合计最多 40 万字。

### 从 Shelf Pilot 交接

保留导出文件首个非空行的标题 `# Shelf Pilot · 经营复核`。Daymark 只把未勾选事项开头的 `YYYY-MM-DD` 读作复查日，缺省时沿用所选日。行末 `#重要` 和 `#可延后` 设置优先级，未标记的按普通处理。每项先预估 30 分钟，可在确认前修改。

货号和商品名按文字保留。例如 `46000M` 不会变成 46,000 分钟，`P1` 不会改变优先级，`A\_B` 会还原为 `A_B`。超出编辑器 200 字限制的标题会以省略号收尾。打开引用即可核对完整原文、依据和行动建议。普通笔记仍按自然语言提取时间与时长。

### 隐私与持久化

示例和个人数据分开。个人空间默认只在当前页面，**刷新前请备份**。可以在「空间与数据」开启本机自动保存、关闭并移除本机副本、下载 JSON 或清空。工作区备份包含笔记、任务、会议、工作时段和复盘。助手问答单独导出，默认不保存。

页面在本地运行，使用规则分流、文本检索和约束求解，无需模型密钥。内容安全策略禁止应用主动连接网络接口。普通本机存储和备份文件都是明文，同源页面可以访问同一存储区域。处理敏感资料时建议在自己的独立本地站点运行并关闭持久化。

ICS 采用当地浮动时间，仅包含所选日未完成的排定任务和固定会议。存在冲突时先处理冲突。文件不会邀请他人，也不会连接日历账户。

## 从 nanobot 移植了什么

这是基于 [HKUDS/nanobot 固定提交 `c969fd9`](https://github.com/HKUDS/nanobot/tree/c969fd951e59b6f908322cb77e8bb562cfca8944) 的独立浏览器改造项目。上游使用 Python。Daymark 在 [nanobot.mjs](nanobot.mjs) 重写了三个子集，保留原版 [MIT 许可与版权](LICENSE.nanobot.txt)。

| 原版代码 | 移植部分 | 用在 Daymark 的地方 |
| --- | --- | --- |
| [ToolRegistry](https://github.com/HKUDS/nanobot/blob/c969fd951e59b6f908322cb77e8bb562cfca8944/nanobot/agent/tools/registry.py) | 注册、受限视图、定义缓存、参数解包、精确名称调用 | [本地工具](assistant.mjs) 只用于查资料、检查日程、提取候选和预排，写入由独立的确认界面完成 |
| [Session](https://github.com/HKUDS/nanobot/blob/c969fd951e59b6f908322cb77e8bb562cfca8944/nanobot/session/manager.py) | 消息追加、归档位置、文本回放、回合边界 | 追问沿用最近引用。支持读取含 `messages` 的 SessionPayload JSON，跳过工具调用、命令和附件 |
| [MemoryStore](https://github.com/HKUDS/nanobot/blob/c969fd951e59b6f908322cb77e8bb562cfca8944/nanobot/agent/memory.py) | `memory/history.jsonl` 的游标、时间戳和正文校验 | 保留原始行号和游标，重复游标与无效记录会计数。可单独导入 `MEMORY.md` |

不会搜索用户的 nanobot 工作区或读取 SQLite。只处理手动选择的文件。会话中的文字仅作为资料，命令和工具结果不会重放。JSON 和 JSONL 的引用行号指向导入后可见的文本，记忆条目的标题另外标出原始 JSONL 行号。

### 自己增加的能力

**可追查的检索。** [library.mjs](library.mjs) 按行建立倒排索引，中文拆为单字和相邻双字，英文和版本号保留词元。使用 BM25 打分，完整短语提高排名，非待办问题降低清单行权重。回答保留原文、来源和行号。这里使用字面检索，完全不同的同义词可能找不到。

**可核验的排程。** [schedule.mjs](schedule.mjs) 先从工作时段扣除固定安排，再用子集动态规划选择不可拆分的任务。重要、普通、可延后分别计 9、4、1 分，当日到期翻倍。同分偏好更多任务，再偏好更早完成。每个任务子集只保留最早完成时刻，后续任务能在较晚时刻接上的，较早时刻也能等到同一空档。记录前驱即可还原具体时间线。

有 n 个可排任务、g 个连续空档时，时间复杂度为 O(n × 2ⁿ × g)，辅助空间 O(2ⁿ)。最多 14 个可排任务时求全局最优，更多时按权重、截止时间分批，每批最多 14 项，只保证批内最优。每个日期独立试排，未完成任务可以滚入后续日期，过期任务等待手动改期。

## 复现实验

核心和测试只需要 Node.js 22+。克隆仓库后进入 Daymark 子目录。下方测试、上游对照和本地启动命令都从这个目录运行。

```sh
git clone https://github.com/SteinsGatee/agent-learning.git
cd agent-learning/docs/daymark-agent
node --test daymark.test.mjs
node bench.mjs
```

| 对照 | 结果 |
| --- | --- |
| 100 个随机小日程，每个 6 项，逐分钟穷举所有排列前缀 | 动态规划与穷举的总分、数量、结束时刻全部一致 |
| 固定种子 713，200 个合成工作日，每天 10 项，优先级贪心与子集求解对比 | 总分 10,112 → 10,996，142 天提高，58 天相同 |
| 内置 3 份笔记，8 个手工标注问题，完整子串与混合 BM25 比较 | 首条命中 4/8 → 8/8，仅描述这组小样例 |

在一次 Node.js 24.24.0、macOS arm64 实测中，14 项全部可安排时求解中位数约 0.76 ms。2,400 行合成笔记建索引约 7.7 ms，单次查询约 1.45 ms。机器、内容与浏览器会影响耗时。

### 对照上游 Python 注册表

[compare-upstream.py](compare-upstream.py) 直接载入原版注册表并向两个实现注册同样的只读回显工具。固定提交下，**12 组调用和 3 份定义快照一致**。检查覆盖正确调用、包装参数、错误名称、拒绝调用、禁用工具和移除工具后刷新缓存。比较成功结果及拒绝状态，不要求两种语言的错误文案相同。这个测试仅覆盖注册表子集。

```sh
git clone https://github.com/HKUDS/nanobot.git ../nanobot-reference
git -C ../nanobot-reference checkout c969fd951e59b6f908322cb77e8bb562cfca8944
python3.12 -m venv .venv
.venv/bin/python -m pip install 'pydantic>=2,<3'
PYTHONPATH=../nanobot-reference .venv/bin/python compare-upstream.py
```

### 本地运行和修改

Daymark 目录内的 `workspace.js` 已打包。运行 `python3 -m http.server 8080 --bind 127.0.0.1` 后访问 [本机工作台](http://127.0.0.1:8080/)。改源码时运行 `npm ci` 和 `npm run build`。界面使用 React、Lucide、GSAP 和 Lenis，依赖许可见 [NOTICE.txt](NOTICE.txt)。

[项目仓库](https://github.com/SteinsGatee/agent-learning/tree/main/docs/daymark-agent) · [在线体验](https://steinsgatee.github.io/agent-learning/daymark-agent/)
