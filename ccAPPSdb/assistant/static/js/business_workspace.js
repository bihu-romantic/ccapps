(()=>{'use strict';
const $=id=>document.getElementById(id),pages=JSON.parse($('business-pages').textContent),groups=JSON.parse($('business-workspaces').textContent);
const locationUrl=new URL(location.href),prefix=location.pathname.replace(/\/assistant\/workspace\/$/,''),frame=$('business-frame');
const requestedWorkspaceParam=locationUrl.searchParams.get('workspace');
const knownAgents=['quote','forecast','inventory','distribution','supply','schedule'];
const requestedAgent=knownAgents.find(key=>key===requestedWorkspaceParam)||null;
const agentEntry=requestedAgent&&groups[requestedAgent]?requestedAgent:null;
const agentUnavailable=!!requestedAgent&&!groups[requestedAgent];
const quoteEntry=agentEntry==='quote';
const AGENT_NAMES={quote:'智能报价',forecast:'需求预测',inventory:'库存管理',distribution:'供应链优化',supply:'生产计划',schedule:'排产调度'};
const visibilityStorageKey='ccapps.workspace.visibility.'+(document.body.dataset.userId||'current');let savedVisibility={};try{savedVisibility=JSON.parse(localStorage.getItem(visibilityStorageKey)||'{}')||{};}catch(_){}
function saveVisibility(){try{localStorage.setItem(visibilityStorageKey,JSON.stringify({nav:showNav,data:showData}));}catch(_){}}
let executionStep=['forecast','inventory','distribution','supply','schedule'].includes(locationUrl.searchParams.get('step'))?locationUrl.searchParams.get('step'):null;let workspace='overview',page=null,showNav=false,showData=false;
if($('business-nav'))$('business-nav').textContent=showNav?'隐藏导航栏':'显示导航栏';if($('business-data'))$('business-data').textContent=showData?'隐藏数据管理':'显示数据管理';
if(requestedAgent){
 // MCP deep-link: scenario stays switchable; agent list is locked to this agent.
 showNav=false;showData=false;
 for(const id of ['business-nav','business-data']){const el=$(id);if(el)el.hidden=true;}
 if(quoteEntry){const el=$('business-execution-panel');if(el)el.hidden=true;}
 if(agentEntry&&['forecast','inventory','distribution','supply','schedule'].includes(agentEntry))executionStep=agentEntry;
 document.querySelectorAll('[data-workspace]').forEach(button=>{
  button.hidden=button.dataset.workspace!==requestedAgent;
 });
}
function showBlank(agent){
 const blank=$('business-blank');
 if(blank)blank.hidden=false;
 frame.hidden=true;frame.removeAttribute('src');
 if($('business-open'))$('business-open').hidden=true;
 workspace=agent||workspace;page=null;
 document.body.dataset.assistantAgent=workspace;
 if($('workspace-current'))$('workspace-current').textContent=AGENT_NAMES[workspace]||workspace;
 document.querySelectorAll('[data-workspace]').forEach(button=>button.toggleAttribute('aria-current',button.dataset.workspace===workspace));
 if($('business-current'))$('business-current').textContent='选择页面';
 if($('business-execution-panel'))$('business-execution-panel').hidden=true;
 if($('business-dropdown')){for(const button of $('business-dropdown').querySelectorAll('[data-business-page]'))button.hidden=true;}
 updateUrl();
}
function hideBlank(){const blank=$('business-blank');if(blank)blank.hidden=true;}
function workspaceParam(){return requestedAgent?'workspace':'view';}
function updateUrl(){const url=new URL(location.href);url.searchParams.delete(requestedAgent?'view':'workspace');url.searchParams.set(workspaceParam(),workspace);if(page)url.searchParams.set('page',page);else url.searchParams.delete('page');if(page==='execute'&&executionStep)url.searchParams.set('step',executionStep);else url.searchParams.delete('step');history.replaceState(null,'',url.pathname+url.search);}
function menu(){const related=(workspace==='overview'?['home','quotation','quote','execute','forecast','forecast_report','inventory','stock','routes','plan_editor','supply','workorder','purchase','distribution','simulation','schedule','resource_orders','resources','parameters'].filter(key=>pages[key]):(groups[workspace]?.pages||[])).filter((key,index,keys)=>keys.findIndex(other=>pages[other].path===pages[key].path)===index);const buttons=[...document.querySelectorAll('[data-business-page]')];for(const key of related){const button=buttons.find(button=>button.dataset.businessPage===key);if(button)button.parentElement.appendChild(button);}buttons.forEach(button=>{button.hidden=!related.includes(button.dataset.businessPage);button.toggleAttribute('aria-current',button.dataset.businessPage===page);});for(const option of $('business-choice').options)option.hidden=!related.includes(option.value);const actions=[...document.querySelectorAll('[data-execute-step]')];actions.forEach(button=>button.hidden=workspace!=='overview'&&button.dataset.executeStep!==workspace);if($('business-execute')){const visible=actions.filter(button=>!button.hidden);const quoteMode=workspace==='quote';if($('business-execution-panel')){$('business-execution-panel').hidden=!visible.length&&!quoteMode;$('business-execution-panel-label').textContent=quoteMode?'':'▶ 执行';$('business-execution-panel').querySelector('summary').setAttribute('aria-disabled',String(quoteMode));if(quoteMode)$('business-execution-panel').open=false;}$('business-execute').hidden=!visible.length&&!quoteMode;$('business-execute-label').hidden=!visible.length&&!quoteMode;const summary=$('business-execute').querySelector('summary');summary.setAttribute('aria-disabled',String(quoteMode));summary.title=quoteMode?'请在订单报价页面操作询期和报价':'';if(quoteMode)$('business-execute').open=false;const chosen=visible.find(button=>button.dataset.executeStep===executionStep);$('business-execute-current').textContent=quoteMode?'':chosen?.textContent||'选择执行项';$('business-run-button').hidden=quoteMode||!visible.length;$('business-run-button').disabled=executionBusy||!chosen;if($('business-run-settings')){$('business-run-settings').hidden=quoteMode||!['distribution','supply','schedule'].includes(executionStep);if($('business-run-settings').hidden)$('business-run-settings').open=false;}}}
function pageLabel(key){return key==='parameters'||key.endsWith('_parameters')?'参数配置':pages[key].name;}
function openPage(key){if(!pages[key])return;hideBlank();const target=prefix+pages[key].path+(key==='execute'&&executionStep?'&workspace_step='+executionStep:'');if(page===key&&frame.getAttribute('src')===target){$('business-current').textContent=pageLabel(key);menu();updateUrl();return;}page=key;$('business-choice').value=key;$('business-current').textContent=pageLabel(key);frame.dataset.workspaceVisibility=visibilityCss();frame.style.visibility='hidden';frame.hidden=false;frame.src=target;$('business-open').href=frame.src;$('business-open').hidden=false;document.title=pages[key].name+' · '+scenario();menu();updateUrl();}
function scenario(){return prefix.replace(/^\//,'')||'default';}
function selectWorkspace(key,requested){if(['supply_dashboard','schedule_dashboard'].includes(requested))requested='home';if(key!=='overview'&&!groups[key]){if(requestedAgent&&knownAgents.includes(key)){showBlank(key);return;}key='overview';}hideBlank();if(workspace!==key)executionStep=key!=='overview'&&['forecast','inventory','distribution','supply','schedule'].includes(key)?key:null;workspace=key;document.body.dataset.assistantAgent=key;$('workspace-current').textContent=key==='overview'?'总览':groups[key].name;document.querySelectorAll('[data-workspace]').forEach(button=>button.toggleAttribute('aria-current',button.dataset.workspace===key));if(key==='overview'){if(['supply_dashboard','schedule_dashboard'].includes(requested))requested='home';const target=pages[requested]?requested:'home';if(pages[target])openPage(target);}else{const allowed=groups[key].pages.includes(requested)||requested===key+'_parameters'||requested==='parameters'||requested==='execute';const target=pages[requested]&&allowed?requested:groups[key].main;openPage(target);}}
$('business-choice').addEventListener('change',()=>openPage($('business-choice').value));
function inferWorkspace(key){if(['home','parameters','execute'].includes(key))return 'overview';return Object.keys(groups).find(name=>groups[name].main===key)||Object.keys(groups).find(name=>groups[name].pages.includes(key))||Object.keys(groups)[0]||'overview';}
document.querySelectorAll('[data-business-page]').forEach(button=>button.addEventListener('click',()=>{openPage(button.dataset.businessPage);$('business-dropdown').open=false;}));
document.querySelectorAll('[data-workspace]').forEach(button=>button.addEventListener('click',()=>{selectWorkspace(button.dataset.workspace);$('workspace-dropdown').open=false;}));

$('business-execute')?.querySelector('summary').addEventListener('click',event=>{if(workspace==='quote')event.preventDefault();});
function executionOptions(){if(!['distribution','supply','schedule'].includes(executionStep))return {};const plantype=document.querySelector('[name=execution-plantype]:checked').value;return {plantype,constraints:plantype==='2'?[]:[...document.querySelectorAll('[name=execution-constraint]:checked')].map(input=>input.value)};}
document.querySelectorAll('[name=execution-plantype]').forEach(input=>input.addEventListener('change',()=>{const unconstrained=input.checked&&input.value==='2';$('business-run-constraints').disabled=unconstrained;$('business-unconstrained-note').hidden=!unconstrained;}));
$('business-execution-panel')?.querySelector('summary').addEventListener('click',event=>{if(workspace==='quote')event.preventDefault();});
let executionBusy=false;
function executionLock(locked){executionBusy=locked;document.querySelectorAll('[data-execute-step]').forEach(button=>button.disabled=locked);$('business-execute')?.setAttribute('aria-busy',String(locked));document.querySelectorAll('[name=execution-plantype]').forEach(input=>input.disabled=locked);if($('business-run-constraints'))$('business-run-constraints').disabled=locked||document.querySelector('[name=execution-plantype]:checked')?.value==='2';if($('business-run-button'))$('business-run-button').disabled=locked||!executionStep;}
async function watchTask(id,label){try{const response=await fetch(prefix+'/assistant/operations/tasks/'+id+'/',{headers:{Accept:'application/json'}});const task=await response.json();if(!response.ok)throw Error(task.error||'任务状态读取失败');const state={Waiting:'等待执行',Done:'已完成',Failed:'执行失败',Canceled:'已取消'}[task.status]||task.status;$('business-execution-status').textContent=label+' · '+state;if(['Done','Failed','Canceled'].includes(task.status)||task.finished){executionLock(false);return;}setTimeout(()=>watchTask(id,label),2000);}catch(error){$('business-execution-status').textContent=label+'已提交，状态暂时无法读取，请查看任务。';executionLock(false);}}
document.querySelectorAll('[data-execute-step]').forEach(button=>button.addEventListener('click',()=>{if(executionBusy)return;executionStep=button.dataset.executeStep;$('business-execute').open=false;menu();$('business-execution-status').textContent='已选择'+button.textContent.trim()+'，点击执行开始。';}));
$('business-run-button')?.addEventListener('click',async(event)=>{
 event.preventDefault();event.stopPropagation();
 if(executionBusy)return;const step=executionStep,button=document.querySelector('[data-execute-step="'+step+'"]');if(!button||button.hidden||!['forecast','inventory','distribution','supply','schedule'].includes(step))return;
 try{const win=frame.contentWindow;if(win.location.pathname===prefix+'/data/common/parameter/'){const table=win.jQuery?.('#grid');if(!table?.[0]?.grid){$('business-execution-status').textContent='参数页面正在加载，请稍后执行。';return;}if(typeof win.editrow==='number'&&typeof win.editcol==='number')table.jqGrid('saveCell',win.editrow,win.editcol);if(table.jqGrid('getChangedCells','dirty').length){$('business-execution-status').textContent='参数尚未保存，请先保存参数后执行。';return;}}}catch(_){$('business-execution-status').textContent='暂时无法检查参数，请稍后重试。';return;}

 $('business-execute-current').textContent=button.textContent;$('business-execute').open=false;if($('business-execution-panel'))$('business-execution-panel').open=false;executionLock(true);$('business-execution-status').textContent='正在提交'+button.textContent+'…';
 let response;
 try{response=await fetch(prefix+'/assistant/operations/'+step+'/submit/',{method:'POST',headers:{'Content-Type':'application/json','X-CSRFToken':document.querySelector('[name=csrfmiddlewaretoken]').value},body:JSON.stringify(executionOptions())});const result=await response.json();if(!response.ok){executionLock(false);throw Error(result.error||'提交失败');}if(!result.task_id)throw Error('未收到任务编号');$('business-execution-status').textContent=button.textContent+'已提交';watchTask(result.task_id,button.textContent);}catch(error){$('business-execution-status').textContent=response&&!response.ok?error.message:'连接中断，请核对任务状态后再操作，避免重复提交。';}
});
document.querySelectorAll('[data-scenario-url]').forEach(button=>button.addEventListener('click',()=>{const url=new URL(button.dataset.scenarioUrl,location.origin);url.searchParams.set(workspaceParam(),workspace);if(page)url.searchParams.set('page',page);location.assign(url.pathname+url.search);}));
function closeMenus(except){document.querySelectorAll('.scenario-dropdown').forEach(menu=>{if(except&&(menu===except||menu.contains(except)))return;menu.open=false;});}
document.querySelectorAll('.scenario-dropdown').forEach(menu=>menu.addEventListener('toggle',()=>{if(menu.open)closeMenus(menu);}));
document.addEventListener('click',event=>document.querySelectorAll('.scenario-dropdown').forEach(menu=>{if(!menu.contains(event.target))menu.open=false;}));
window.addEventListener('blur',()=>closeMenus());
document.addEventListener('keydown',event=>{if(event.key==='Escape')closeMenus();});
function visibilityCss(){return '#top-bar .brand{display:none!important}#assistant-panel,#assistant-toggle,#assistant-splitter,#assistant-reopen{display:none!important}#assistant-main-wrapper{min-width:0!important;width:100%!important}'+(!showNav?'#top-bar,#breadcrumbs-container{display:none!important}':'')+(!showData?'#activity-bar,#sidebar-panel,#sidebar-overlay{display:none!important}:root{--activity-bar-width:0px!important;--sidebar-open:0px!important}body{padding-left:0!important}':'')+'body,#sidebar-panel,#activity-bar,#assistant-main-wrapper{transition:none!important}';}
function applyVisibility(){frame.dataset.workspaceVisibility=visibilityCss();try{const doc=frame.contentDocument;if(!doc?.head)return;let style=doc.getElementById('business-visibility');if(!style){style=doc.createElement('style');style.id='business-visibility';doc.head.appendChild(style);}style.textContent=frame.dataset.workspaceVisibility;if(!doc._workspaceMenuBound){doc._workspaceMenuBound=true;doc.addEventListener('pointerdown',()=>closeMenus(),true);}}catch(_){}}
$('business-nav')?.addEventListener('click',()=>{showNav=!showNav;saveVisibility();$('business-nav').textContent=showNav?'隐藏导航栏':'显示导航栏';applyVisibility();});
$('business-data')?.addEventListener('click',()=>{showData=!showData;saveVisibility();$('business-data').textContent=showData?'隐藏数据管理':'显示数据管理';applyVisibility();if(showData){try{const icon=frame.contentDocument.querySelector('#activity-bar .activity-icon.has-panel');if(icon&&!icon.classList.contains('active'))icon.click();}catch(_){}}});
const navHistory=[];let navIndex=-1,navNavigating=false;
function updateNavButtons(){if($('business-back'))$('business-back').disabled=navIndex<=0;if($('business-forward'))$('business-forward').disabled=navIndex>=navHistory.length-1;if($('business-reload'))$('business-reload').disabled=frame.hidden||!frame.getAttribute('src');}
$('business-back')?.addEventListener('click',()=>{if(navIndex<=0)return;navIndex--;navNavigating=true;frame.style.visibility='hidden';frame.src=navHistory[navIndex];updateNavButtons();});
$('business-forward')?.addEventListener('click',()=>{if(navIndex>=navHistory.length-1)return;navIndex++;navNavigating=true;frame.style.visibility='hidden';frame.src=navHistory[navIndex];updateNavButtons();});
$('business-reload')?.addEventListener('click',()=>{if(frame.hidden||!frame.getAttribute('src'))return;frame.style.visibility='hidden';try{frame.contentWindow.location.reload();}catch(_){frame.src=frame.src;}});
frame.addEventListener('load',()=>{applyVisibility();frame.style.visibility='visible';try{const current=new URL(frame.contentWindow.location.href);if(navNavigating){navNavigating=false;}else if(navHistory[navIndex]!==current.href){navHistory.splice(navIndex+1);navHistory.push(current.href);navIndex=navHistory.length-1;}$('business-open').href=current.href;updateNavButtons();const matches=key=>{const target=new URL(prefix+pages[key].path,location.origin);return target.pathname===current.pathname&&[...target.searchParams].every(([name,value])=>current.searchParams.get(name)===value);};if(page&&matches(page))return;const found=Object.keys(pages).find(matches);if(found&&found!==page){page=found;$('business-choice').value=found;$('business-current').textContent=pageLabel(found);$('business-open').href=current.href;menu();updateUrl();}}catch(_){navNavigating=false;updateNavButtons();}});
window.addEventListener('message',event=>{if(event.origin!==location.origin||event.source!==frame.contentWindow||event.data?.type!=='business-page-location')return;try{const url=new URL(event.data.url);if(url.origin===location.origin&&url.pathname===prefix+'/data/common/parameter/')$('business-open').href=url.href;}catch(_){}});
const requested=locationUrl.searchParams.get('page'),requestedWorkspace=locationUrl.searchParams.get('view')||requestedWorkspaceParam;
if(agentUnavailable)showBlank(requestedAgent);
else selectWorkspace(agentEntry||requestedWorkspace||(pages[requested]?inferWorkspace(requested):'overview'),requested);
if(quoteEntry&&$('business-execution-panel'))$('business-execution-panel').hidden=true;
if($('scenario-features-open')){
 const dialog=$('scenario-features-dialog'),message=$('scenario-features-message'),save=$('scenario-features-save');
 let revision=null,loaded=false;
 const checks=[...document.querySelectorAll('[name="scenario-feature"]')];
 $('scenario-features-open').addEventListener('click',async()=>{
  document.querySelector('#scenario-selector details').open=false;
  loaded=false;save.disabled=true;message.textContent='正在读取当前场景配置…';dialog.showModal();
  try{
   const response=await fetch($('scenario-features-open').dataset.url,{credentials:'same-origin'});
   const data=await response.json();if(!response.ok)throw new Error(data.error||'读取配置失败');
   revision=data.revision;checks.forEach(input=>input.checked=data.enabled.includes(input.value));
   loaded=true;save.disabled=false;message.textContent='';
  }catch(error){message.textContent=error.message||'读取配置失败';}
 });
 $('scenario-features-close').addEventListener('click',()=>dialog.close());
 $('scenario-features-all').addEventListener('click',()=>checks.forEach(input=>input.checked=true));
 $('scenario-features-form').addEventListener('submit',async event=>{
  event.preventDefault();if(!loaded||save.disabled)return;
  save.disabled=true;message.textContent='正在保存场景配置…';
  try{
   const response=await fetch($('scenario-features-open').dataset.url,{method:'POST',credentials:'same-origin',
    headers:{'Content-Type':'application/json','X-CSRFToken':document.querySelector('[name="csrfmiddlewaretoken"]').value},
    body:JSON.stringify({enabled:checks.filter(input=>input.checked).map(input=>input.value),revision})});
   const data=await response.json();if(!response.ok)throw new Error(data.error||'保存失败');
   location.reload();
  }catch(error){message.textContent=error.message||'保存失败';save.disabled=false;}
 });
}
})();
