# Agent 学习手册

[打开学习首页](https://steinsgatee.github.io/agent-learning/) · [查看服务部署检查](https://github.com/SteinsGatee/agent-learning/actions/runs/46833945894)

按用途浏览十个项目，展开名称就能看到一个使用场景和实测结果。页首的 PlanWeave 任务图可以点选，各节点及依赖来自 CLI 的真实输出。GitHub Pages 托管学习资料和交互示例。桌面应用在 Mac 上打开，带数据库的应用和 Harness 工作台在本机或你自己的服务器上运行。

## 在另一台机器重跑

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
