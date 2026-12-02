const storageKey='agent-learning.plan.v1';
const titles=['实现示例改动','梳理用户流程','确定视觉方向','组装原型','检查易用性','准备演示摘要'];
async function start() {
  const response=await fetch('../data/planweave.json');
  if(!response.ok)throw Error();
  const tasks=(await response.json()).tasksPreview;
  let saved=[];try{saved=JSON.parse(localStorage.getItem(storageKey))||[];}catch{}
  const completed=new Set();
  for(const task of tasks)if(Array.isArray(saved)&&saved.includes(task.taskId)&&task.dependsOn.every(d=>completed.has(d)))completed.add(task.taskId);
  const container=document.getElementById('tasks');
  const rows=tasks.map((task,i)=>{
    const row=document.createElement('li'),label=document.createElement('div'),note=document.createElement('small'),button=document.createElement('button');
    label.textContent=task.taskId+' · '+titles[i];label.title=task.title;label.append(note);row.append(label,button);container.append(row);
    button.addEventListener('click',()=>{
      if(completed.has(task.taskId))completed.delete(task.taskId);else completed.add(task.taskId);
      let stored=true;try{localStorage.setItem(storageKey,JSON.stringify([...completed]));}catch{stored=false;}
      draw(stored);
    });
    return {task,note,button};
  });
  function draw(stored=true){
    for(const {task,note,button} of rows){
      const waiting=task.dependsOn.filter(id=>!completed.has(id));
      const done=completed.has(task.taskId);
      const downstream=task.dependents.some(id=>completed.has(id));
      button.disabled=done?downstream:waiting.length>0;
      button.textContent=done?'撤销完成':'标记完成';button.setAttribute('aria-label',task.taskId+' '+button.textContent);
      note.textContent=done?(downstream?'已完成 · 先撤销下游任务才能修改':'已完成'):waiting.length?'等待 '+waiting.join('、'):'已就绪';
    }
    document.getElementById('progress').textContent='已完成 '+completed.size+' / '+tasks.length+(stored?'':' · 当前浏览器未允许保存');
  }
  draw();
}
start().catch(()=>document.getElementById('progress').textContent='无法载入示例，请刷新重试。');
