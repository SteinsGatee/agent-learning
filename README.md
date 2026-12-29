# Agent 学习手册

[打开学习首页](https://steinsgatee.github.io/agent-learning/) · [十个项目的云端启动记录](https://steinsgatee.github.io/agent-learning/data/cloud-check.json) · [查看服务部署检查](https://github.com/SteinsGatee/agent-learning/actions/runs/46833945894)

按用途浏览十个项目，展开名称就能看到一个使用场景和实测结果。页首的 PlanWeave 任务图可以点选，各节点及依赖来自 CLI 的真实输出。每个项目旁的「完整 README」打开对应源码版本的上游全文，有中文时优先中文。「网页直开」提供 DSH Workflow Canvas 原版画布编辑、PlanWeave 示例依赖练习、HTML 学习卡的编辑与下载。这三项直接在浏览器运行。「本机运行」给出其余项目的原版启动方式。

## 三个可以直接操作的开源改造

可以从 [Akuya 知识库的 23 道项目实操](https://steinsgatee.github.io/akuya-knowledge/#agent-labs) 进入每个工具。也可以先试 [小模型选工具](https://steinsgatee.github.io/agent-learning/agent-dojo/clinic.html)，再回看同一道问题在四个模型上的实测结果。

每个目录都包含独立源码、测试、实机截图、改造说明和上游许可。打开网页就能试，导入自己的资料前请先查看相应项目的数据保存说明。

| 主题 | 来源 | 第一个实验 | 说明 |
| --- | --- | --- | --- |
| [Daymark](https://steinsgatee.github.io/agent-learning/daymark-agent/) · 个人助理 | nanobot | 导入纪要，核对出处，保留固定会议后重新排程。 | [源码与对照](docs/daymark-agent/) |
| [Crew Lab](https://steinsgatee.github.io/agent-learning/crew-lab/) · 多 Agent 协作 | LangGraph.js | 启动并行审校，点击 D1、D2 的原文，处理 1,284 与 1,248 的冲突。 | [源码与对照](docs/crew-lab/) |
| [Agent Dojo](https://steinsgatee.github.io/agent-learning/agent-dojo/) · 动手学 Agent | learn-claude-code | 在第一关把库存字段换成可售量，再用新样例检验。 | [源码与对照](docs/agent-dojo/) |

还可以从 [Shelf Pilot](https://steinsgatee.github.io/shelf-pilot/) 的待办页导出未完成事项，交给 Daymark 排程。把经营简报和另一份不同来源的记录导入 Crew Lab，检查冲突后再决定如何交付。

## 本机微调实验

**[Agent Atelier 训练报告](https://steinsgatee.github.io/agent-learning/agent-atelier/)** · [复现实验](agent-tuning/)

同一个 Qwen3 0.6B 底座分别学习三种工具选择策略。在 [多智能体协作](https://steinsgatee.github.io/agent-learning/agent-atelier/#multi/5) 中看两名成员如何处理凭证缺失，在 [个人助理](https://steinsgatee.github.io/agent-learning/agent-atelier/#personal/8) 中检查拒绝投递的分支，在 [自进化策略](https://steinsgatee.github.io/agent-learning/agent-atelier/#evolve/6) 中看公开订单通过后仍然需要撤回的情况。网页提供 20 条默认场景的实际运行记录。下载源码后可以在 Apple Silicon 上训练，调整场景参数，再比较原始模型和微调版。

## 可选的云工作区

仓库所有者可以直接[进入已部署的私有启动台](https://agent-learning-4j74gjxpgx5p37qvv-8310.app.github.dev/)，或[恢复同一台云电脑](https://agent-learning-4j74gjxpgx5p37qvv.github.dev/)。以下为其他账号创建自己的实例时的步骤。

1. [创建这个仓库的 Codespace](https://codespaces.new/SteinsGatee/agent-learning?quickstart=1)。首次构建会安装 Linux 桌面、Chrome、Docker、Rust 和 Node。可在 [我的 Codespaces](https://github.com/codespaces) 中恢复已有工作区。
2. 打开端口 **8310** 的「原版项目启动台」，选项目并点击「启动原版」。若没有自动打开，在网页版编辑器底部 **Ports / 端口** 页签中打开 8310。
3. 就绪后点击「打开云桌面」进入私有端口 **6080**。浏览器中运行真实的原版窗口。刷新、关闭标签后可回到同一个工作区，工作区停止后需先恢复。
4. 在公开首页展开项目，进入「云工作区原版（可选）」后保存你的 **8310** 转发地址，之后可直接跳到所选项目。停止学习时可在 GitHub 停止 Codespace，费用与配额由账号的 GitHub 计划决定。

| 项目 | 云电脑上运行的内容 |
| --- | --- |
| MemoryBread | 上游 React 界面、Rust 核心、模型管理 API 与创作 API。macOS 屏幕采集和 Apple Vision OCR 仅在受支持的 Mac 上运行。模型推理和向量索引需另行配置。 |
| Claude-Mem | 上游 Worker、SQLite 和可查询的记忆查看器。与 Claude Code 等客户端的集成按需设置。 |
| DeepSeek Harness | 官方 Web 工作台。对话需在自己的工作区登录或提供模型配置。 |
| DSH World、DSH Workflow Canvas | 同一官方 Harness 中的两个原版插件，分别从设置和会话右侧面板使用。 |
| DSH Superagent Prototype | 独立 Harness 和 Superagent 面板。处理真实工单前需单独配置机器人账号、仓库和模型。 |
| Multica | 官方容器中的 Web、API 与 PostgreSQL。未设置邮件时，可运行下方日志命令查看自己刚申请的验证码。 |
| Tencent LoopForge | 官方容器、MySQL 和工作流平台。支持 Docker 任务沙箱。 |
| PlanWeave | 官方 Linux 桌面安装包，在云桌面中显示完整 Electron 窗口。 |
| HTML Workbench | 上游 Python 编辑服务和真实 HTML 文件，可编辑、预览、保存。 |

Multica 在云工作区终端查看最近的登录日志：

```sh
cd projects/multica
docker compose -p agent-learning-multica -f docker-compose.selfhost.yml logs --tail 50 backend
```

[Linux 桌面与原版应用检查](https://github.com/SteinsGatee/agent-learning/actions/runs/46837648730) · [从启动台打开云桌面窗口的端到端检查](https://github.com/SteinsGatee/agent-learning/actions/runs/46838232058) · [MemoryBread 四项云端组件检查](https://github.com/SteinsGatee/agent-learning/actions/runs/46838447557)

## 在本机独立重跑

```sh
git clone --recurse-submodules --shallow-submodules https://github.com/SteinsGatee/agent-learning.git
cd agent-learning
```

代码通过 Git 子模块锁定到本次使用的提交；每个项目保留原作者、许可证和更新历史。仓库里已有代码时，可运行 `git submodule update --init --recursive --depth 1`。以下命令均从本仓库根目录执行。已经运行的服务可以直接打开，再次启动前先退出原进程。Harness 命令会在终端打印本机专用登录链接。以下 Node 项目使用 Node 24.22，Harness 插件安装另需 pnpm。

<a id="run-memorybread"></a>
### MemoryBread · 桌面记忆

在 Apple 芯片 Mac 上执行 `scripts/lab.sh memorybread`。首次运行使用 GitHub CLI 获取 0.4.4 官方应用。打开「记忆面包」后，可自行选择采集权限和模型。本次核对了桌面进程、核心引擎和健康接口。个人屏幕内容不属于本仓库的样本。

<a id="run-multica"></a>
### Multica · 团队看板

使用 Docker 与 Compose 执行 `scripts/stack.sh multica`，打开 [本机工作台](http://localhost:3000)。后台 API 的 [健康检查](http://localhost:8080/health) 可检验数据库连接与服务状态。测试使用 v0.13.0 官方镜像，GitHub 的临时运行器已完成启动检查。这台 Mac 也启动了独立的 PostgreSQL 17、后端和前端，登录页与健康接口均返回 200。首次登录按 [上游自托管手册](https://github.com/multica-ai/multica/blob/main/SELF_HOSTING.md) 获取验证码。首页展示的 [工作台概览图](https://github.com/multica-ai/multica/blob/main/apps/docs/public/images/docs/workspace-overview.webp) 由 Multica 项目提供。

<a id="run-deepseek-harness"></a>
### DeepSeek Harness · 工作台

执行 `scripts/lab.sh harness`，打开终端输出的 3080 端口链接。本仓库使用独立的 DSH 配置，同时安装 World 和 Workflow Canvas。进入新会话后可选择模型，或先看插件界面。本次测试覆盖工作台及插件加载。模型密钥由使用者在自己的工作台设置中填写。

<a id="run-dsh-world"></a>
### DSH World · 角色世界

与 DeepSeek Harness 共用一个入口。执行 `scripts/lab.sh harness`，在设置里打开世界控制台。可从 [本机世界列表](http://127.0.0.1:3080/dsh-world/worlds) 查看本次启动生成的 default 世界。Mac 实测 978 项，960 项通过，15 项跳过。3 项失败涉及可选的 SnowLuma 进程检测与启动等待。此次未连接微信、QQ 或电脑控制。

<a id="run-dsh-workflow-canvas"></a>
### DSH Workflow Canvas · 工作流画布

执行 `scripts/lab.sh harness`。进入会话后打开右侧面板，选择 Workflow，编辑节点和依赖。1.7.4 已随宿主安装。单独重跑 124 项测试可执行 `(cd projects/dsh-workflow-canvas && npm test)`。让节点调用模型需要先为 Harness 配置模型。

<a id="run-dsh-superagent-prototype"></a>
### DSH Superagent Prototype · 仓库助手

执行 `scripts/lab.sh superagent`，打开终端输出的 3082 端口链接，选择 Superagent。它使用与其他插件独立的 0.2.1-rc.3 宿主。状态接口能读取队列和待配置项。处理真实工单前还需专用机器人账号、仓库和模型。完整上游自检为 `(cd projects/dsh-superagent-prototype && pnpm check)`。

<a id="run-loopforge"></a>
### Tencent LoopForge · 交付流程

使用 Docker 与 Compose 执行 `scripts/stack.sh loopforge`，打开 [本机 LoopForge](http://127.0.0.1:8090)。首个账号成为管理员。登录后进入演示项目，选择 **Platform check · script & approval** 即可尝试脚本与审批。GitHub 部署检查启动了平台及 MySQL 并读取首页。本机的原生服务也已连接 MySQL，首页和健康接口返回 200。本机任务沙箱需要可用的 Docker，审批全流程和模型任务尚未实测。

<a id="run-planweave"></a>
### PlanWeave · 任务图

执行 `scripts/lab.sh planweave`，导入上游随附的 Basic PlanWeave Example，终端会显示任务和依赖。运行过的示例保留在本机。这次得到 6 个任务、7 个工作块和 1 个评审块。可以直接打开 [这次的 JSON 输出](https://steinsgatee.github.io/agent-learning/data/planweave.json)。

<a id="run-claude-mem"></a>
### Claude-Mem · 跨会话记忆

安装 Bun 后执行 `scripts/lab.sh claude-mem`，打开 [本机记忆查看器](http://127.0.0.1:37779)。本示例使用独立数据库，已写入并读回「Agent Learning 学习卡」。要接入实际编程工具，可按 [上游说明](https://github.com/thedotmack/claude-mem#quick-start) 选择集成。

<a id="run-html-workbench"></a>
### HTML Workbench · 可视化编辑

需要 Python 3.9 或更高版本。执行 `scripts/lab.sh html-workbench`，打开 JSON 输出的 url。你可以在编辑器里直接改学习卡、预览并保存到本机副本。上游 66 项服务与保存测试通过。同一个文件也有 [在线预览](https://steinsgatee.github.io/agent-learning/examples/notebook.html)。

## 更新学习首页

`scripts/build_site.py` 保存项目介绍，`docs/data/planweave.json` 提供图中的依赖。修改后执行 `python3 scripts/build_site.py` 并提交 `docs/`。GitHub Pages 从 main 分支的 docs 目录发布。

首页动效由 GSAP 编排，Lenis 处理滚轮滚动，主按钮使用 React Bits 的 [Magnet 组件](https://github.com/DavidHDev/react-bits/blob/249231e58bac4a16e209634509ace340beab6e6e/src/content/Animations/Magnet/Magnet.jsx)。修改 `ui/motion.jsx` 后，在 `ui/` 运行 `npm ci && npm run build`。将生成的 `docs/assets/motion/` 一起提交即可发布。开启系统的「减少动态效果」会保留原生滚动与静态任务图。
