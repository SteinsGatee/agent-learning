const select=document.querySelector('#projects'),start=document.querySelector('#start'),statusEl=document.querySelector('#status'),log=document.querySelector('#log');
const hints={
 'memorybread':'打开上游记忆面包界面。系统屏幕采集和 Apple Vision OCR 依赖 macOS。',
 'dsh-world':'进入 Harness 后打开设置中的世界控制台。模型和可选聊天渠道由你配置。',
 'dsh-workflow-canvas':'进入 Harness 会话，在右侧面板选择 Workflow。需要对话时再配置模型。',
 'dsh-superagent-prototype':'打开左侧的 Superagent 面板。连接 GitHub 工单需要独立机器人账号。',
 'deepseek-harness':'首次会话需要登录 DeepSeek 或自行添加模型 API Key。',
 'multica':'打开登录页。未配置邮件时，可从 Multica 后端日志中查看为自己生成的验证码。',
 'loopforge':'首次注册的用户成为管理员。演示项目里的脚本和审批流程可以独立于模型运行。',
 'claude-mem':'查看器连接本工作区的独立 SQLite 记忆库。编程工具的会话集成可另行配置。',
 'planweave':'打开 Linux 版 PlanWeave Desktop，可以在画布里操作官方示例。',
 'html-workbench':'打开随仓库提供的学习卡副本，可以编辑、预览并保存到云工作区。'
};
let csrf='',jobs={};
function update(){
 const job=jobs[select.value]||{state:'idle',log:''};
 document.querySelector('#hint').textContent=hints[select.value]||'';
 start.disabled=!csrf||job.state==='starting';start.textContent=job.state==='ready'?'再次打开原版':job.state==='failed'?'重新启动':'启动原版';
 statusEl.textContent={idle:'等待启动',starting:'正在准备，首次安装可能需要几分钟。',ready:'已打开，请进入云桌面。',failed:'启动失败，可展开日志查看原因。'}[job.state];
 log.textContent=job.log||'尚无启动日志。';
}
async function refresh(){try{const r=await fetch('/api/status',{cache:'no-store'});if(!r.ok)throw Error();const data=await r.json();csrf=data.csrf;jobs=data.jobs;const a=document.querySelector('#desktop');a.href=data.desktop;a.hidden=false;update();}catch{csrf='';start.disabled=true;statusEl.textContent='无法连接云工作区。请确认 Codespace 正在运行，并已登录 GitHub。';}}
(async()=>{const entries=await (await fetch('/projects.json')).json();for(const [k,name] of entries)select.add(new Option(name,k));const initial=location.hash.slice(1);if(entries.some(([k])=>k===initial))select.value=initial;await refresh();setInterval(refresh,3500);})();
select.onchange=()=>{history.replaceState(null,'','#'+select.value);update();};
start.onclick=async()=>{start.disabled=true;try{const r=await fetch('/api/start',{method:'POST',headers:{'Content-Type':'application/json','X-Lab-CSRF':csrf},body:JSON.stringify({project:select.value})});if(!r.ok)throw Error();await refresh();}catch{statusEl.textContent='启动请求失败，请刷新后重试。';start.disabled=false;}};
