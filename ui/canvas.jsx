import React from 'react';
import {createRoot} from 'react-dom/client';

const panel=document.getElementById('panel');
const root=createRoot(panel);
// Supply the plugin's sidebar registration API. Graph editing and persistence
// stay inside the original component. The optional agent services are absent.
window.__ModuleLoader__={load(definition){
  const plugin=definition.factory(name=>{
    if(name==='react')return React;
    throw Error('Unsupported canvas module: '+name);
  });
  const scope={
    effect:register=>register(),
    sidebarRightTabs:{register:()=>()=>{}},
    slots:{inject:(_name,register)=>register(),register:(_descriptor,render)=>{
      root.render(render({sessionId:'agent-learning-browser'}));
      return ()=>root.unmount();
    }}
  };
  plugin.apply({inject:(_services,register)=>register(scope),get:name=>name==='locale'?{getLocale:()=> 'zh-CN'}:undefined});
}};
import('../projects/dsh-workflow-canvas/client.js').catch(()=>{
  panel.textContent='画布未能载入，请刷新页面重试。';
});
