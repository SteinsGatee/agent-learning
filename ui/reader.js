import {marked} from 'marked';
import DOMPurify from 'dompurify';

const element = id => document.getElementById(id);
const params = new URLSearchParams(location.search);
const key = params.get('project');
const localNotes = {
  memorybread:'记忆采集和 OCR 需要 Mac 的系统权限。原版使用本机桌面应用。',
  'deepseek-harness':'本机启动 Harness 后，在浏览器里打开终端显示的登录地址。',
  'dsh-world':'在本机启动 Harness，再从设置打开世界控制台。',
  'dsh-workflow-canvas':'网页可独立编辑画布。要让助手执行节点，请启动本机 Harness。',
  'dsh-superagent-prototype':'本机运行专用 Harness 后，在浏览器打开 Superagent 面板。处理工单还需配置仓库、机器人和模型。',
  multica:'Web、API 和数据库可一起运行在自己的电脑上，再用浏览器打开工作台。',
  loopforge:'在自己的电脑上运行平台与 MySQL，再用浏览器打开工作流。',
  'claude-mem':'在电脑上运行 Worker 后，用浏览器查看保存在本机的记忆。',
  planweave:'网页版可练习示例依赖。完整项目可用本机的桌面版或 CLI。',
  'html-workbench':'网页练习可编辑、预览和下载 HTML。要用原版可视化编辑器读写磁盘文件，请启动本机 Python 服务。'
};
let revision=0;
async function showDocument(project, doc) {
  const current=++revision;
  const filename=doc.path.split('/').map(encodeURIComponent).join('/');
  const file=project.repo+'/'+project.commit+'/'+filename;
  const raw='https://raw.githubusercontent.com/'+file;
  const source='https://github.com/'+project.repo+'/blob/'+project.commit+'/'+filename;
  const remote=element('source'); remote.href=source; remote.hidden=false;
  element('toc').hidden=true;element('toc').open=false;
  element('content').replaceChildren();element('status').textContent='正在载入原文…';
  const buttons=element('languages').querySelectorAll('button');
  buttons.forEach(b=>b.setAttribute('aria-pressed',String(b.textContent===doc.lang)));
  const urls=[doc.copy,raw,'https://cdn.jsdelivr.net/gh/'+project.repo+'@'+project.commit+'/'+filename].filter(Boolean);
  let markdown;
  for(const url of urls){
    try {const response=await fetch(url,{signal:AbortSignal.timeout(9000)});if(!response.ok)continue;markdown=await response.text();break;} catch {}
  }
  if(current!==revision)return;
  if(!markdown){element('status').textContent='原文暂时无法载入，可点击上方链接阅读 GitHub 原文。';return;}
  const safe=DOMPurify.sanitize(marked.parse(markdown),{RETURN_DOM_FRAGMENT:true,ADD_TAGS:['picture','source','video'],FORBID_TAGS:['style','iframe','form','input','button'],SANITIZE_NAMED_PROPS:true,FORBID_ATTR:['style','autoplay']});
  for(const node of safe.querySelectorAll('[id],[name]')){
    const id=(node.getAttribute('id')||node.getAttribute('name')).replace(/^user-content-/,'');
    node.removeAttribute('name');node.id='read-'+id;
  }
  for(const node of safe.querySelectorAll('[srcset]')){
    const value=node.getAttribute('srcset');node.removeAttribute('srcset');
    const sources=value.split(',').map(item=>{
      const [path,size]=item.trim().split(/\s+/);
      try{const url=new URL(path,raw);return ['https:','http:'].includes(url.protocol)&&(!size||/^\d+(?:\.\d+)?[wx]$/.test(size))?url.href+(size?' '+size:''):'';}catch{return '';}
    }).filter(Boolean);
    if(sources.length)node.setAttribute('srcset',sources.join(', '));
  }
  for(const node of safe.querySelectorAll('a[href],img[src],video[src],source[src]')){
    const link=node.tagName==='A';const attr=link?'href':'src';const value=node.getAttribute(attr);
    if(link && value.startsWith('#')) {node.setAttribute('href','#read-'+value.slice(1));continue;}
    let url;
    try {url=new URL(value,link?source:raw);} catch {node.removeAttribute(attr);continue;}
    if(!['https:','http:',...(link?['mailto:']:[])].includes(url.protocol)){node.removeAttribute(attr);continue;}
    node.setAttribute(attr,url.href);
    if(node.tagName==='IMG')node.loading='lazy';
  }
  const ids=new Set([...safe.querySelectorAll('[id]')].map(el=>el.id));
  for(const heading of safe.querySelectorAll('h1,h2,h3,h4,h5,h6')){
    if(heading.id)continue;
    const base='read-'+heading.textContent.trim().toLowerCase().replace(/[^\p{L}\p{M}\p{N}\s_-]/gu,'').replace(/\s/g,'-');
    let id=base,n=0;while(ids.has(id))id=base+'-'+ ++n;ids.add(id);heading.id=id;
  }
  const list=element('toc').querySelector('ul');list.replaceChildren();
  for(const heading of safe.querySelectorAll('h2')){
    if(!heading.textContent.trim())continue;
    const row=document.createElement('li'),link=document.createElement('a');link.textContent=heading.textContent;
    link.href='#'+encodeURIComponent(heading.id);row.append(link);list.append(row);
  }
  element('toc').hidden=list.children.length<2;
  element('content').append(safe);
  element('status').textContent='上游版本 '+project.commit.slice(0,7);
  if(location.hash.startsWith('#read-')){try{document.getElementById(decodeURIComponent(location.hash.slice(1)))?.scrollIntoView();}catch{}}
}
async function start(){
  const index=await (await fetch('projects.json')).json();
  if(!Object.hasOwn(index,key))throw new Error('请从项目目录选择一个项目。');
  const project=index[key];document.title=project.name+' · 完整介绍';element('name').textContent=project.name;element('intro').textContent=project.description;
  element('local').hidden=params.get('view')!=='local';element('why').textContent=localNotes[key];
  const commands={memorybread:'scripts/lab.sh memorybread',multica:'scripts/stack.sh multica',loopforge:'scripts/stack.sh loopforge','dsh-superagent-prototype':'scripts/lab.sh superagent','claude-mem':'scripts/lab.sh claude-mem','html-workbench':'scripts/lab.sh html-workbench',planweave:'scripts/lab.sh planweave'};
  element('command').textContent=commands[key]||'scripts/lab.sh harness';
  const localUrl={multica:'http://localhost:3000/login',loopforge:'http://127.0.0.1:8090/','claude-mem':'http://127.0.0.1:37779/'}[key];
  if(localUrl){element('local-app').href=localUrl;element('local-app').rel='noreferrer';element('local-app').hidden=false;}
  const practice={planweave:'plan.html','dsh-workflow-canvas':'canvas.html','html-workbench':'editor.html'}[key];
  const action=element('practice');action.href=practice?'../play/'+practice:'?project='+key+'&view=local';
  action.textContent=practice?'网页直开':'查看本机运行方式';action.hidden=!practice&&!element('local').hidden;
  element('steps').href='https://github.com/SteinsGatee/agent-learning#run-'+key;
  if(project.documents.length>1)for(const doc of project.documents){const b=document.createElement('button');b.textContent=doc.lang;b.onclick=()=>showDocument(project,doc);element('languages').append(b);}
  await showDocument(project,project.documents[0]);
}
start().catch(e=>{element('status').textContent=e.message;});
