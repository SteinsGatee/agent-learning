"""Build the static study guide. No dependencies outside Python."""
from html import escape
import json
import math
from browser_pages import build_readers
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
REPO = "https://github.com/SteinsGatee/agent-learning"
projects = [
    ("memorybread","MemoryBread","记忆与检索","桌面应用","把每天看过、写过的内容整理成可以回查的工作记忆。","例如写周报时，可以从本机时间线找回当天处理的资料。首次使用时由你选择采集范围。","云端组件已验证","GitHub Linux 环境已运行上游 React 界面、Rust 核心、模型管理和创作服务。Apple 芯片 Mac 上也已打开 0.4.4 桌面版。云电脑无法采集你 Mac 的屏幕，也无法使用 Apple Vision OCR。","xiaoyao5137/memorybread"),
    ("claude-mem","Claude-Mem","记忆与检索","记忆服务","让编程助手下次开工时找回上次做过的事。","它可以把编程会话里的观察存进本地数据库。先看空白查看器，再决定要接入哪个编辑器。","查看器已启动","17.2.0 的 Worker 已建立独立 SQLite 数据库。通过写入接口保存了「Agent Learning 学习卡」，随后从观察列表读回了同一条记录。","thedotmack/claude-mem"),
    ("deepseek-harness","DeepSeek Harness","宿主与插件","插件宿主","给模型、工具和会话提供同一个可以扩展的工作台。","先打开一个新会话，看看模型选择器和右侧面板。下方的 World 和 Workflow Canvas 都安装在这个工作台里。","工作台已启动","GitHub Linux 和本机都已启动 0.2.2-rc.5 的工作台。模型选择和插件入口均已加载，真实模型对话还需要配置供应商。","deepseek-ai/deepseek-harness"),
    ("dsh-world","DSH World","宿主与插件","Harness 插件","给陪伴角色一个能保留记忆、日记和房间的世界。","在世界控制台里看角色所处的房间和记忆。跨渠道聊天、电脑操作和模型驱动的生活需单独配置。","默认世界已验证","0.8.7 已装入 Harness，世界列表接口返回 default。Mac 上的上游测试有 960 项通过、15 项跳过，3 项与 SnowLuma 进程检测相关的测试失败。","chenkezhen480/dsh-world"),
    ("dsh-workflow-canvas","DSH Workflow Canvas","宿主与插件","Harness 插件","用节点和连线画出多个助手之间的分工。","一个节点写初稿，另一个节点审稿。你可以指定先后顺序，也可以设置在关键步骤停下来等人确认。","画布插件已安装","1.7.4 已装入 Harness，124 项上游测试通过。可在新会话的右侧面板添加 Workflow。模型驱动的整条工作流尚未执行。","Wasabi2575/dsh-workflow-canvas"),
    ("dsh-superagent-prototype","DSH Superagent Prototype","宿主与插件","仓库助手原型","把一个 GitHub 仓库里收到的请求变成待办事项。","它可以为每个请求开独立会话，完成后回到原讨论交付结果。研究原型使用专门的机器人账号。","面板已启动","独立 Harness 配置在 3082 端口启动。状态接口返回队列为空，并提示配置 GitHub 仓库。1,197 项上游测试通过。本次没有连接机器人账号或发起 PR。","deepseek-ai/dsh-superagent-prototype"),
    ("multica","Multica","协作与交付","团队看板","像给同事分派任务一样，把一张工单交给 AI 助手。","工作台把负责人、进度、讨论与交付结果放在同一张卡上。下面是你提供的官方概览图。","看板已启动","GitHub Linux 环境运行了 v0.13.0 的官方容器组合，Web 登录页和后端健康检查通过。首次使用需自行登录并创建工作区。","multica-ai/multica"),
    ("loopforge","Tencent LoopForge","协作与交付","交付工作流","把开发、脚本检查和人工审批串成可重复的流程。","上游自带一个不用模型密钥的例子。脚本生成报告，人确认以后流程继续。","平台已启动","官方 Linux 容器组合在 GitHub 成功启动，平台连接 MySQL 并返回首页。本机也通过健康检查。云端使用 Docker 提供任务沙箱，模型任务和人工审批流程尚未实测。","Tencent/LoopForge"),
    ("planweave","PlanWeave","协作与交付","任务图与 CLI","把大计划拆成彼此依赖、可以逐项领取的小任务。","从一个简单改动开始，两项工作并行，之后再合并成原型。页首的任务图来自这次真实导入的示例。","示例已运行","官方 Linux 桌面版 0.5.0 已在远程图形环境打开。CLI 导入官方示例，读出 6 个任务、7 个工作块、1 个评审块和 0 个诊断问题。","GaosCode/PlanWeave"),
    ("html-workbench","HTML Workbench","编辑工具","本地可视化编辑器","直接在浏览器里改 HTML 页面，再把修改存回文件。","打开示例学习卡，选中文字修改，再切到预览检查。编辑服务只指向本次示例目录。","编辑器已启动","示例文件通过自包含校验，0 个错误、0 个警告。浏览器打开了示例副本，能看到图层、预览与保存控件。上游 66 项服务与保存测试通过。","alienzhou/html-workbench"),
]
graph = json.loads((DOCS / "data/planweave.json").read_text())
titles = ["实现示例改动","梳理用户流程","确定视觉方向","组装原型","检查易用性","准备演示摘要"]
positions = [(50,139),(157,83),(185,198),(290,128),(405,58),(425,188)]
nodes = []
edges = []
for i, task in enumerate(graph["tasksPreview"]):
    x,y = positions[i]
    prereqs = task["dependsOn"]
    text = titles[i] + (" · 等待 " + "、".join(prereqs) if prereqs else " · 可领取")
    task_id = task["taskId"]
    nodes.append(f'<g role="button" tabindex="0" aria-label="{task_id} {text}" aria-pressed="{str(i==0).lower()}" data-detail="{text}"><title>{task_id} {text}</title><rect class="hit" x="{x-31}" y="{y-21}" width="62" height="42"/><circle cx="{x}" cy="{y}" r="6"/><text x="{x}" y="{y-14}" text-anchor="middle">{task_id}</text></g>')
    for dep in prereqs:
        px,py = positions[int(dep[-3:])-1]
        mid = (px+x)/2
        edges.append(f'<path class="dependency" data-to="{task_id}" d="M{px},{py} C{mid},{py} {mid},{y} {x},{y}"/>')

# Project a ruled surface behind the interactive dependency diagram.
def surface(u, v):
    ridge = math.exp(-((u - .50 - .23 * math.sin(5*v))/.25)**2)
    wave = math.sin(7*u - 3*v + .4) * math.sin(math.pi*u)
    return (6 + 430*u + 80*v, 142 + 103*v - 56*u - (82*ridge + 21*wave)*(.57+.43*math.sin(math.pi*v)))
def path(points):
    return "M" + " L".join(f"{x:.1f},{y:.1f}" for x,y in points)
strips = []
for k in range(43):
    v = k/43
    back = [surface(i/76,v) for i in range(77)]
    front = [surface(i/76,(k+1)/43) for i in range(77)]
    strips.append(f'<path d="{path(back+list(reversed(front)))} Z" fill="rgb({42+int(28*v)},{66+int(28*v)},183)"/><path d="{path(front)}" fill="none" stroke="#bbcbff" stroke-width=".75"/>')
for k in range(61):
    curve = [surface(k/60,i/52) for i in range(53)]
    strips.append(f'<path d="{path(curve)}" fill="none" stroke="#afc2ff" stroke-width=".54" opacity=".74"/>')
filters = ["全部", "网页直开", "记忆与检索", "宿主与插件", "协作与交付", "编辑工具"]
symbols = {
    "memorybread": '<rect x="4" y="6" width="16" height="13" rx="3"/><path d="M8 10h8m-8 4h5"/>',
    "claude-mem": '<ellipse cx="12" cy="7" rx="8" ry="3"/><path d="M4 7v10c0 4 16 4 16 0V7M4 12c0 4 16 4 16 0"/>',
    "deepseek-harness": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="m7 9 3 3-3 3m6 0h4"/>',
    "dsh-world": '<circle cx="12" cy="12" r="9"/><ellipse cx="12" cy="12" rx="4" ry="9"/><path d="M3 12h18"/>',
    "dsh-workflow-canvas": '<path d="M7 12h4V6h5m-5 6v6h5"/><rect x="2" y="10" width="5" height="4"/><rect x="16" y="4" width="5" height="4"/><rect x="16" y="16" width="5" height="4"/>',
    "dsh-superagent-prototype": '<rect x="4" y="7" width="16" height="12" rx="3"/><path d="M12 7V3m-4 9h1m5 0h1m-6 4h6"/>',
    "multica": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M10 4v16m5-11h3m-3 4h3"/>',
    "loopforge": '<path d="M4 12a8 8 0 0 1 14-5l2 2m0-5v5h-5M20 12a8 8 0 0 1-14 5l-2-2m0 5v-5h5"/>',
    "planweave": '<path d="m5 12 7-7 7 7-7 7z"/><path d="M5 12h14M12 5v14"/>',
    "html-workbench": '<path d="m8 7-5 5 5 5m8-10 5 5-5 5m-3-13-2 16"/>',
}
build_readers(projects)
direct = {'dsh-workflow-canvas':'canvas.html','planweave':'plan.html','html-workbench':'editor.html'}
rows = []
for key,name,cat,kind,desc,usage,state,result,source in projects:
    links = [("本机启动步骤",f"{REPO}#run-{key}"),("上游项目","https://github.com/"+source)]
    guide = "read/?project=" + key
    launch = "play/" + direct[key] if key in direct else guide + "&view=local"
    label = "网页直开" if key in direct else "本机运行"
    links.insert(0, ("云工作区原版（可选）", "cloud/?project="+key))
    media = ""
    if key == "multica":
        media = '<a href="assets/multica-workspace.webp"><img loading="lazy" src="assets/multica-workspace.webp" alt="Multica 官方工作台概览，工单按处理阶段分栏。"></a>'
        links.append(("概览图原始出处","https://github.com/multica-ai/multica/blob/main/apps/docs/public/images/docs/workspace-overview.webp"))
    if key == "planweave":
        links.append(("查看 CLI 原始结果","data/planweave.json"))
    if key == "html-workbench":
        links.append(("在线体验示例页面","examples/notebook.html"))
    if key in {"loopforge","multica"}:
        links.append(("查看部署检查","https://github.com/SteinsGatee/agent-learning/actions/workflows/services.yml"))
    actions = " ".join(f'<a href="{escape(url)}">{title}</a>' for title,url in links)
    icon = f'<svg viewBox="0 0 24 24" aria-hidden="true">{symbols[key]}</svg>'
    rows.append(f'''<div class="project-row"><details class="item" id="{key}" data-category="{cat}" data-browser="{str(key in direct).lower()}"><summary><span class="project-icon">{icon}</span><div class="name"><h3>{escape(name)}</h3><span class="type">{cat} · {kind}</span></div><span class="desc">{desc}</span><span class="toggle" aria-hidden="true"></span></summary><div class="inner"><h4>可以怎么用</h4><p>{usage}</p><h4>实测结果 <small>{state}</small></h4><p>{result}</p>{media}<div class="links">{actions}</div></div></details><div class="row-actions"><a class="read-link" href="{guide}" aria-label="{name} 完整 README">完整 README</a><a class="cloud-run" href="{launch}" aria-label="{name} {label}">{label} <span aria-hidden="true">↗</span></a></div></div>''')
buttons = ''.join(f'<button type="button" data-category="{f}" aria-pressed="{str(i==0).lower()}">{f}</button>' for i,f in enumerate(filters))
(DOCS / "index.html").write_text(f'''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#243eb5"><meta name="description" content="十个 Agent 开源项目的中文学习手册，配有个人助理、多智能体协作和六关实训场。"><title>Agent 学习手册 · Agent Learning</title><link rel="stylesheet" href="style.css"><link rel="stylesheet" href="assets/motion/home.css"><script defer src="app.js"></script><script type="module" src="assets/motion/home.js"></script></head>
<body><a class="skip" href="#catalog">跳到项目目录</a><header class="wrap"><a class="brand" href="./"><i class="mark" aria-hidden="true"><b></b><b></b><b></b></i>Agent Learning</a><nav aria-label="主导航"><a href="#labs">实验室</a><a href="#web">网页直开</a><a href="{REPO}">GitHub <span aria-hidden="true">↗</span></a></nav></header>
<main class="wrap"><section class="hero" aria-labelledby="title"><div class="hero-copy"><h1 id="title"><em>Agent</em><span>学习手册</span></h1><p>十个开源项目，三个动手实验。<br>在实验室排日程、做审校，或亲手调试 Agent。</p><div id="magnet"><a class="button" href="#catalog">浏览项目 <span aria-hidden="true">↓</span></a></div></div>
<figure class="graph"><figcaption><span class="graph-title">PlanWeave</span><span>交互任务图</span></figcaption><svg class="terrain" viewBox="-12 0 545 258" aria-label="PlanWeave 示例的六项任务依赖图"><g class="surface" aria-hidden="true">{''.join(strips)}</g><g class="routes">{''.join(edges)}</g>{''.join(nodes)}</svg><div class="graph-foot"><span id="task-info" aria-live="polite">实现示例改动 · 可领取</span><a href="#planweave">查看项目</a></div></figure></section>
<section id="labs" aria-labelledby="labs-title">
<div class="lab-head"><h2 id="labs-title">开源改造实验室</h2><a href="https://steinsgatee.github.io/akuya-knowledge/#agent-labs">知识库 · 23 道实操 <span aria-hidden="true">↗</span></a><a href="agent-atelier/">本机训练 · Agent Atelier <span aria-hidden="true">↗</span></a><a href="https://steinsgatee.github.io/shelf-pilot/">真实交易 · Shelf Pilot <span aria-hidden="true">↗</span></a></div>
<div class="lab-deck">
<article id="daymark-agent" class="lab-project">
<a class="lab-preview" href="daymark-agent/" aria-label="打开 Daymark"><img src="daymark-agent/preview.png" alt="Daymark 实际界面" loading="lazy"></a>
<div class="lab-body"><div class="lab-meta"><span>01 / 个人助理</span><span>nanobot</span></div>
<h3><a href="daymark-agent/">Daymark <span aria-hidden="true">↗</span></a></h3>
<p>从笔记里找原句，把会前待办排进真实的日历空档。</p><a class="lab-notes" href="https://github.com/SteinsGatee/agent-learning/tree/main/docs/daymark-agent#readme">源码与改造记录 <span aria-hidden="true">→</span></a></div></article>
<article id="crew-lab" class="lab-project">
<a class="lab-preview" href="crew-lab/" aria-label="打开 Crew Lab"><img src="crew-lab/preview.png" alt="Crew Lab 实际界面" loading="lazy"></a>
<div class="lab-body"><div class="lab-meta"><span>02 / 多 Agent 协作</span><span>LangGraph.js</span></div>
<h3><a href="crew-lab/">Crew Lab <span aria-hidden="true">↗</span></a></h3>
<p>两份周报写了不同的单量。让分析员并行找证据，交给你签批。</p><a class="lab-notes" href="https://github.com/SteinsGatee/agent-learning/tree/main/docs/crew-lab#readme">源码与改造记录 <span aria-hidden="true">→</span></a></div></article>
<article id="agent-dojo" class="lab-project">
<a class="lab-preview" href="agent-dojo/" aria-label="打开 Agent Dojo"><img src="agent-dojo/preview.png" alt="Agent Dojo 实际界面" loading="lazy"></a>
<div class="lab-body"><div class="lab-meta"><span>03 / 动手学 Agent</span><span>learn-claude-code</span></div>
<h3><a href="agent-dojo/">Agent Dojo <span aria-hidden="true">↗</span></a></h3>
<p>亲手改工具调用、记忆和审批策略，在六个实验里验证结果。</p><a class="lab-notes" href="https://github.com/SteinsGatee/agent-learning/tree/main/docs/agent-dojo#readme">源码与改造记录 <span aria-hidden="true">→</span></a></div></article>
</div></section>
<section id="catalog"><div class="catalog-head"><div class="heading"><h2>项目目录</h2><span class="counter" aria-live="polite">10</span></div><div class="tools" aria-label="按用途筛选">{buttons}</div></div>{''.join(rows)}</section></main><footer class="wrap"><span>Agent Learning</span><a href="data/cloud-check.json">2026.12.02 · 云端试跑记录 ↗</a></footer></body></html>
''')
