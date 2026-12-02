(async()=>{
 const params=new URLSearchParams(location.search), id=params.get('project')||'';
 const items=await(await fetch('projects.json')).json();
 const project=items.find(([slug])=>slug===id);
 if(project){document.querySelector('#title').textContent=project[1];document.querySelector('#chosen').textContent=project[1];document.title=project[1]+' · 浏览器运行原版';}
 const notes={
  'memorybread':'记忆面包的屏幕采集和 Apple Vision OCR 依赖 macOS。云版运行原版界面、Rust 核心、模型管理和创作服务。',
  'planweave':'云桌面中打开的是官方 Linux 桌面应用。任务文件留在你的工作区里。',
  'dsh-superagent-prototype':'真实 GitHub 工单需要配置专用机器人账号。',
  'dsh-world':'和 Workflow Canvas 共用 DeepSeek Harness 工作台。进入后打开世界控制台。',
  'dsh-workflow-canvas':'进入 Harness 会话并打开右侧 Workflow 面板。让节点生成内容需要模型。',
  'deepseek-harness':'模型账号和密钥在你自己的云工作区中配置。',
  'html-workbench':'原版编辑器会打开一张示例学习卡，你的修改保存到云工作区文件。',
  'multica':'同一工作区内的 PostgreSQL、API 和前端组成完整工作台。',
  'loopforge':'云工作区内的 Docker 提供数据库与交付平台。可从脚本及人工审批演示开始。',
  'claude-mem':'原版 Worker 和查看器使用本工作区的数据目录。'};
 document.querySelector('#note').textContent=notes[id]||'';
 const key='agent-learning.codespace.name',open=document.querySelector('#open-existing'),create=document.querySelector('#create'),forget=document.querySelector('#forget'),msg=document.querySelector('#message');
 let stored='';try{stored=localStorage.getItem(key)||'';}catch{}
 const valid=s=>/^[a-z0-9]+(?:-[a-z0-9]+)+$/.test(s)&&s.length<=63;
 function show(){const has=valid(stored);const name=has?stored:'agent-learning-4j74gjxpgx5p37qvv';open.hidden=false;open.textContent=has?'在我的工作区打开':'打开已部署的启动台';forget.hidden=!has;create.classList.add('secondary');open.href='https://'+name+'-8310.app.github.dev/'+(project?'#'+project[0]:'');}
 document.querySelector('#connect').onsubmit=e=>{e.preventDefault();try{const u=new URL(document.querySelector('#address').value.trim());if(u.protocol!=='https:'||u.username||u.password||u.port)throw Error();
 const m=/^([a-z0-9-]+)-8310\.app\.github\.dev$/.exec(u.hostname)||/^([a-z0-9-]+)\.github\.dev$/.exec(u.hostname);if(!m||!valid(m[1]))throw Error();stored=m[1];try{localStorage.setItem(key,stored);}catch{}show();msg.textContent='已连接。点击上方「在我的工作区打开」。';}catch{msg.textContent='请输入这个仓库的 Codespace 编辑器地址，或私有 8310 端口的完整 HTTPS 地址。';}};
 forget.onclick=()=>{stored='';try{localStorage.removeItem(key);}catch{}show();msg.textContent='已移除工作区地址。';};show();
})();
