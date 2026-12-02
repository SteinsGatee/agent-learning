const source=document.getElementById('source');
const notice=document.getElementById('notice');
const frame=document.querySelector('iframe');
const download=document.getElementById('download');
const key='agent-learning.html.v1';
let timer;
function preview() {
  const policy="default-src 'none'; style-src 'unsafe-inline'; img-src data:; font-src data:; base-uri 'none'; form-action 'none'";
  const doc=new DOMParser().parseFromString(source.value,'text/html');
  // Keep the preview self-contained, including markup that could navigate the frame.
  doc.querySelectorAll('meta[http-equiv],base,iframe,object,embed,link').forEach(node=>node.remove());
  doc.querySelectorAll('a[href],area[href]').forEach(node=>node.removeAttribute('href'));
  const meta=doc.createElement('meta');meta.httpEquiv='Content-Security-Policy';meta.content=policy;doc.head.prepend(meta);
  frame.srcdoc='<!doctype html>'+doc.documentElement.outerHTML;
}
function changed(){
  try{localStorage.setItem(key,source.value);notice.textContent='草稿已保存到此浏览器';}catch{notice.textContent='浏览器存储不可用，请下载文件保留修改。';}
  clearTimeout(timer);timer=setTimeout(preview,120);
}
source.addEventListener('input',changed);
const input=document.getElementById('file');
input.addEventListener('change',async()=>{
  const file=input.files[0];if(!file)return;
  try{source.value=await file.text();changed();}catch{notice.textContent='文件读取失败，请重新选择。';}
});
download.onclick=()=>{
  const url=URL.createObjectURL(new Blob([source.value],{type:'text/html;charset=utf-8'}));
  const a=document.createElement('a');a.href=url;a.download='学习卡.html';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
};
(async()=>{
  let draft=null;try{draft=localStorage.getItem(key);}catch{}
  if(draft===null){try{const r=await fetch('../examples/notebook.html');if(!r.ok)throw Error();draft=await r.text();}catch{draft='<h1>我的学习卡</h1>';}}
  source.value=draft;source.disabled=false;download.disabled=false;preview();
})();
