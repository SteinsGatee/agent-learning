# Daymark Local · 本机个人助理

把工作安排、笔记和短消息放在同一张桌面上。用一段中文描述计划，先检查真实空档，再决定要不要保存。写工作消息时优先说结论和下一步，随时能回到引用的笔记。

![Daymark 日常工作台，合成测试空间中没有私人日历或任务](preview.png)

## 先试三件事

- **排一个有前提的任务。** 输入「周五 17 点前先核对退货明细 45 分钟，再整理周报 30 分钟」。确认两项时长、共同截止时间和先后关系，再点「预排计划」。可调优先级、锁定时间、指定最短分段或增加固定会议。确认后才能导出 ICS。
- **找依据。** 在知识库搜索「换模型后返工成本」，核对原文，再选为写作来源或安排一段学习时间。公开资料来自 [akuya-knowledge](https://github.com/SteinsGatee/akuya-knowledge)，按段检索并保留笔记和原片入口。本机新增的文本笔记只保存在本机。
- **起草短消息。** 输入「给研发写条消息，今天先不发布，测试还剩 3 组，请明天 10 点前给结果」。在偏好中设置称呼、语气、签名、禁词和写作样例。检查草稿与引用，手动编辑后复制。应用没有发送接口。

## 运行

在 Apple Silicon、macOS 14 或更新版本上使用 Python 3.12。先将 [agent-learning](https://github.com/SteinsGatee/agent-learning) 和 [akuya-knowledge](https://github.com/SteinsGatee/akuya-knowledge) 放在同一目录，按 [Agent Atelier](../agent-tuning/) 的准备步骤把 Qwen3 0.6B 的配置、分词器和权重放在 `../agent-tuning/models/Qwen3-0.6B/`。这里直接加载同一份冻结底座，无需先运行旧的场景训练。

```sh
cd agent-learning/daymark-local
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover
python train_intent.py
python train_intent.py ordering
python train_writer.py
python exam.py
python mac_busy.py install
python daymark.py
```

打开 [本机个人助理](http://127.0.0.1:6491/)，在终端按 Control+C 停止。仓库包含已构建的网页。如需修改界面，可运行 `npm ci` 和 `npm run build`。浏览器依赖见 [NOTICE.txt](NOTICE.txt)。

### Mac 日历与本地存储

[BusyReader.swift](BusyReader.swift) 通过 Apple EventKit 读取日历。首次使用在界面点「读取 Mac 忙闲」。[Apple 规定读取事件须申请完全访问](https://developer.apple.com/documentation/EventKit/accessing-the-event-store)，本项目仅读取占用时段，跳过已取消、标为空闲的事件。读取器没有新建、修改或删除系统事件的代码。可以在偏好中关闭自动读取。

- 已授权且启用后，打开页面、预排时会重新读取忙闲。Mac 时段不写进工作区或备份。也可以导入 ICS，按起始日起展开 120 天，支持重复、例外和时区。手动导入的日程会在确认后保留。
- 笔记、草稿、任务与偏好在 `~/Library/Application Support/Daymark/personal.sqlite3`，属于当前系统用户。存储与主动导出的 JSON 备份均为明文。恢复前会提示替换范围。不同标签页使用版本号防止互相覆盖。
- 本机应用只监听 `127.0.0.1:6491`。训练数据来自代码中的合成案例，用户的笔记、日历、消息和写作样例不参与梯度更新。真实资料只在本机使用，点击公开来源会打开对应外部页面。

## 模型与检验

三套独立 LoRA 各有 393,216 个可训练参数，复用 [MLX-LM](https://github.com/ml-explore/mlx-lm) 的层和 Qwen3 的最后六层注意力投影。工作区数据、模型文件与训练目录均不随源码发布。

| 组件 | 初训规模 | 工作方式 |
| --- | ---: | --- |
| [任务理解](train_intent.py) | 633 条 | 在日程、写作、检索和需澄清的动作间选择，明确的格式与越权请求另由应用检查。 |
| [先后关系](ordering.py) | 360 条 | 对照同一句话的不同任务顺序，推断哪一件需要等待，允许手动修改。 |
| [工作正文](train_writer.py) | 320 份，其中短消息 192 份 | 只对回答部分计算完整词表的训练损失。模型起草后，再核对时间、数字、否定、承诺和材料覆盖。 |

[排程器](agenda.py) 以分钟为单位处理工作日、午休、缓冲、截止、锁定与拆分。小规模使用有上限的候选搜索，大规模比较多个拓扑顺序。显示排不下的原因和调整建议，不保证全局最优。请在预览确认时复核自然语言推断。

[起草核查](draft_logic.py) 在模型文本未通过检查时显示「忠实编辑版」和具体原因。只有笔记时保留带出处的原文摘录。写作参考只用于提取排版和表述习惯。

在首轮独立合成题中，模型按细类分对 26/40，应用结合明确意图后分对 37/40。任务依赖为 21/24，另外四条交换任务顺序的对照均通过。32 份草稿中，31 份包含全部必需要点，26 份还符合开头与禁用内容要求，其中工作消息通过 15/20。首轮后加强了编辑指令检查。同一题集在改动后的回归结果为 27/32，工作消息为 15/20。20 份使用了模型正文，12 份显示忠实编辑版。回归不计作新的独立成绩。脚本 [exam.py](exam.py) 分开记录原始分类、应用结果、成稿方式和逐项检查。

本项目沿用 [Daymark 浏览器实验](../docs/daymark-agent/) 的可核对引用和先预览再确认思路。这里的工作区和网页版的本地记录各自独立。
