(() => {
'use strict';
if(document.getElementById('pfAiEdit'))return;
const style=document.createElement('style');
style.textContent=`
#pfAiEdit{position:fixed;right:18px;bottom:18px;width:min(370px,calc(100vw - 24px));height:min(610px,78vh);z-index:80;background:#141722;border:1px solid #45405f;border-radius:16px;box-shadow:0 22px 70px #000b;display:none;flex-direction:column;color:#f3f4f8;font:13px 'DM Sans',sans-serif;overflow:hidden}
#pfAiEdit.open{display:flex}#pfAiEdit header{padding:13px 15px;border-bottom:1px solid #303548;display:flex;justify-content:space-between;align-items:center;font-weight:700}
#pfAiEdit header small{display:block;color:#9298aa;font-weight:400;font-size:10px;margin-top:3px}
#pfAiProjectBar{display:flex;gap:6px;padding:8px 11px;border-bottom:1px solid #303548;background:#10131d}
#pfAiProjectSelect{flex:1;min-width:0;background:#0d1019;color:#f3f4f8;border:1px solid #3a4054;border-radius:7px;padding:7px;font:11px sans-serif}
#pfAiNewProject{white-space:nowrap;font-size:11px!important;padding:6px 8px!important}
#pfAiMemoryStatus{padding:5px 12px;color:#a9a1c7;font-size:10px;border-bottom:1px solid #252a39}
#pfAiMessages{padding:13px;overflow:auto;flex:1;display:flex;flex-direction:column;gap:9px}
.pf-ai-msg{max-width:92%;padding:9px 11px;border-radius:11px;line-height:1.5;white-space:pre-wrap;overflow-wrap:anywhere}
.pf-ai-msg.user{align-self:flex-end;background:#3b3263}.pf-ai-msg.assistant{align-self:flex-start;background:#202536;border:1px solid #34394b}
#pfAiForm{padding:11px;border-top:1px solid #303548;display:grid;grid-template-columns:1fr auto;gap:7px}
#pfAiInput{min-width:0;resize:none;min-height:42px;max-height:110px;background:#0d1019;color:#f3f4f8;border:1px solid #3a4054;border-radius:9px;padding:10px;font:inherit}
#pfAiForm button,#pfAiEdit button{background:#292343;color:#fff;border:1px solid #62528f;border-radius:8px;padding:8px 10px;cursor:pointer}
#pfAiHint{padding:0 13px 10px;color:#9298aa;font-size:10px;line-height:1.5}
#pfAiPending{display:none;margin:0 11px 10px;padding:10px;border:1px solid #7965b5;border-radius:10px;background:#211d32}#pfAiPending.open{display:block}#pfAiPending strong{display:block;margin-bottom:5px}#pfAiPending p{margin:0 0 9px;color:#d4d0e4;line-height:1.45;overflow-wrap:anywhere}#pfAiPending .pf-ai-actions{display:flex;gap:7px}#pfAiPending button{flex:1}#pfAiApply{background:#4c3b82!important;border-color:#a58aff!important}#pfAiCancel{background:#292d3a!important;border-color:#50566a!important}
#pfAiToggle{position:fixed;right:18px;bottom:18px;z-index:79;background:#6e55c5;color:white;border:1px solid #a58aff;border-radius:999px;padding:11px 16px;box-shadow:0 8px 24px #0008;cursor:pointer;font-weight:700}
`;
document.head.appendChild(style);
const toggle=document.createElement('button');toggle.id='pfAiToggle';toggle.textContent='✦ AI Edit Mode';document.body.appendChild(toggle);
const panel=document.createElement('section');panel.id='pfAiEdit';panel.innerHTML='<header><div>✦ AI EDIT MODE<small>Conversational layer editor · local commands</small></div><button id="pfAiClose" aria-label="Close">×</button></header><div id="pfAiProjectBar"><select id="pfAiProjectSelect" aria-label="Saved projects"><option>Loading saved sessions…</option></select><button id="pfAiNewProject" type="button">+ New</button></div><div id="pfAiMemoryStatus">Local project memory · connecting…</div><div id="pfAiMessages"></div><div id="pfAiHint">Works with editable OCR/text/table layers. Proposed changes are previewed before they are applied.</div><div id="pfAiPending" aria-live="polite"><strong>Review proposed edit</strong><p id="pfAiPendingText"></p><div class="pf-ai-actions"><button id="pfAiApply" type="button">Apply edit</button><button id="pfAiCancel" type="button">Cancel</button></div></div><form id="pfAiForm"><textarea id="pfAiInput" rows="2" placeholder="Describe the edit…"></textarea><button type="submit">Send</button></form>';
document.body.appendChild(panel);
const $=id=>document.getElementById(id),messages=$('pfAiMessages');
const history=[];let pendingAction=null,currentProjectId=null,loadingProject=false,savedProjectState=null,memorySaveTimer=null;
async function memoryRequest(url,options={}){const response=await fetch(url,options);if(!response.ok){const body=await response.json().catch(()=>({detail:'Project memory request failed'}));throw new Error(body.detail||'Project memory request failed')}return response.json()}
function memoryStatus(text){$('pfAiMemoryStatus').textContent=text}
function persistEvent(event_type,content='',role=null,payload={}){if(!currentProjectId||loadingProject)return Promise.resolve();return memoryRequest('/api/projects/'+encodeURIComponent(currentProjectId)+'/events',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({event_type,content,role,payload})}).then(()=>memoryStatus('Saved locally · history and edit log')).catch(error=>memoryStatus('Memory save error · '+error.message))}
async function saveProjectState(){if(!currentProjectId||!window.PF_GET_PROJECT)return;const project=window.PF_GET_PROJECT(),canvas=document.getElementById('canvas');await memoryRequest('/api/projects/'+encodeURIComponent(currentProjectId)+'/state',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({format:project.format,version:project.version,layers:project.layers,activeLayer:project.active||null,sourceName:window.PF_CURRENT_DOCUMENT_NAME||'',canvasWidth:canvas?.width||0,canvasHeight:canvas?.height||0,pageIndex:window.PF_CURRENT_PAGE_INDEX||0,updatedAt:new Date().toISOString()})});memoryStatus('Saved locally · conversation, edits and layer state')}
window.PF_PROJECT_STATE_CHANGED=()=>{clearTimeout(memorySaveTimer);memorySaveTimer=setTimeout(()=>saveProjectState().catch(error=>memoryStatus('Layer state save error · '+error.message)),700)};
window.PF_RECORD_MEMORY_EVENT=(type,content,payload={})=>persistEvent(type,content,null,payload);
window.PF_RESTORE_SAVED_LAYER_STATE=(fileName,width,height,pageIndex=0)=>{if(!savedProjectState)return false;const match=savedProjectState.sourceName===fileName&&savedProjectState.canvasWidth===width&&savedProjectState.canvasHeight===height&&(savedProjectState.pageIndex||0)===pageIndex;if(match&&Array.isArray(savedProjectState.layers)&&window.PF_LOAD_PROJECT_LAYERS){window.PF_LOAD_PROJECT_LAYERS(savedProjectState.layers,savedProjectState.activeLayer);memoryStatus('Restored saved editable layers for '+fileName);return true}return false};
function say(text,role='assistant',persist=true){const node=document.createElement('div');node.className='pf-ai-msg '+role;node.textContent=text;messages.appendChild(node);messages.scrollTop=messages.scrollHeight;history.push({role,text});if(persist)persistEvent('chat_message',text,role);}
function targetFrom(text){const m=text.match(/(?:text|heading|title|paragraph|layer)\s+["“']?([^"”']{2,50})["”']?/i);return m?m[1].trim():''}
function parse(input){
 const s=input.trim(),low=s.toLowerCase();let m;
 if(/^(undo|undo that|go back|last edit undo|pichla edit undo|wapas karo|undo kar do)$/i.test(s))return {action:'undo'};
 if(/^(redo|restore that)$/i.test(s))return {action:'redo'};
 if((m=s.match(/(?:add|insert)\s+(?:a\s+)?(?:new\s+)?text(?:\s+(?:saying|with|:))?\s+["“']?(.+?)["”']?$/i)))return {action:'add_text',text:m[1]};
 if((m=s.match(/(?:text|heading|title)\s+(?:add|likh)\s+(?:karo|do)\s*[\"“']?(.+?)[\"”']?$/i)))return {action:'add_text',text:m[1]};
 if((m=s.match(/(?:replace|change|update)\s+(?:the\s+)?(?:selected\s+)?(?:text|heading|title|paragraph|layer)?\s*(?:to|with|as)\s+["“']?(.+?)["”']?$/i)))return {action:'replace_text',text:m[1],target:targetFrom(s)};
 if((m=s.match(/(?:heading|title|text|paragraph)\s+ko\s+(.+?)\s+(?:kar do|se replace kar do|likh do)$/i)))return {action:'replace_text',text:m[1],target:''};
 if((m=s.match(/(?:font size|text size|make .*?)(?:\s+to)?\s*(\d{1,3})\s*(?:px)?/i)))return {action:'set_font_size',fontSize:Number(m[1])};
 if((m=s.match(/(?:font size|text size|font|size)\s*(\d{1,3})\s*(?:px)?\s*(?:kar do|set kar do)?/i)))return {action:'set_font_size',fontSize:Number(m[1])};
 if((m=s.match(/(?:set|change|make)\s+(?:text\s+)?colou?r\s+(?:to\s+)?(#[0-9a-f]{6}|red|blue|black|white|green)/i))){const colors={red:'#ff0000',blue:'#0000ff',black:'#000000',white:'#ffffff',green:'#008000'};return {action:'set_color',color:colors[m[1].toLowerCase()]||m[1]}}
 if(/align.*center|center align|center mein|center kar do|beech mein/i.test(low))return {action:'set_alignment',alignment:'center'};
 if(/align.*right|right align|right mein|right kar do/i.test(low))return {action:'set_alignment',alignment:'right'};
 if(/align.*left|left align|left mein|left kar do/i.test(low))return {action:'set_alignment',alignment:'left'};
 if(/add (a )?(new )?column|insert column|column add|column jod|ek column/i.test(low))return {action:'add_table_column'};
 if(/add (a )?(new )?row|insert row|row add|row jod|ek row/i.test(low))return {action:'add_table_row'};
 if((m=s.match(/(?:move|shift)\s+(?:it\s+)?(left|right|up|down)(?:\s+(\d+)\s*(?:px)?)?/i))){const n=Number(m[2]||20);return {action:'move',dx:m[1].toLowerCase()==='left'?-n:m[1].toLowerCase()==='right'?n:0,dy:m[1].toLowerCase()==='up'?-n:m[1].toLowerCase()==='down'?n:0}}
 if(/delete|remove selected/i.test(low))return {action:'delete'};
 return null;
}
function describeAction(intent){
 const names={replace_text:'Replace text',add_text:'Add text layer',set_font_size:'Change font size',set_color:'Change text color',set_alignment:'Change alignment',move:'Move layer',delete:'Delete layer',add_table_row:'Add table row',add_table_column:'Add table column',set_cell:'Edit table cell',undo:'Undo last edit',redo:'Redo last edit'};
 const details=[];
 if(intent.text!==undefined)details.push('Text: '+String(intent.text).slice(0,180));
 if(intent.fontSize!==undefined)details.push('Font size: '+intent.fontSize+' px');
 if(intent.color)details.push('Color: '+intent.color);
 if(intent.alignment)details.push('Alignment: '+intent.alignment);
 if(intent.dx||intent.dy)details.push('Offset: '+(intent.dx||0)+' px horizontal, '+(intent.dy||0)+' px vertical');
 if(intent.row!==undefined||intent.column!==undefined)details.push('Cell: row '+(intent.row||'?')+', column '+(intent.column||'?'));
 const layer=(window.PF_AI_LAYERS?window.PF_AI_LAYERS():[]).find(item=>item.id===intent.layerId)||null;
 if(layer)details.push('Target: '+layer.name+' ('+layer.id+')');
 if(intent.action==='delete')details.push('This operation removes the target layer.');
 return (names[intent.action]||'Document edit')+(details.length?'\n'+details.join('\n'):'');
}
function propose(intent,reply=''){
 pendingAction=intent;
 $('pfAiPendingText').textContent=(reply?reply+'\n\n':'')+describeAction(intent);
 $('pfAiPending').classList.add('open');
 persistEvent('edit_proposed',reply||'Edit proposed',null,{action:intent});
 $('pfAiApply').focus();
}
$('pfAiApply').onclick=()=>{
 if(!pendingAction)return;
 const intent=pendingAction;pendingAction=null;$('pfAiPending').classList.remove('open');
 const result=window.PF_AI_EXEC?window.PF_AI_EXEC(intent):{ok:false,message:'Layer editor is not ready.'};
 persistEvent('edit_applied',result.message||'Operation processed.',null,{action:intent,result});
 saveProjectState().catch(error=>memoryStatus('Layer state save error · '+error.message));
 say(result.message||'Operation processed.');
};
$('pfAiCancel').onclick=()=>{if(!pendingAction)return;const cancelled=pendingAction;pendingAction=null;$('pfAiPending').classList.remove('open');persistEvent('edit_cancelled','Proposed edit cancelled',null,{action:cancelled});say('Proposed edit cancelled. No document changes were made.');};
async function execute(input){
 const send=$('pfAiForm').querySelector('button[type="submit"]');
 send.disabled=true;send.textContent='…';
 try{
  let aiResult=null;
  const response=await fetch('/api/ai/edit',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({
   message:input,
   layers:window.PF_AI_LAYERS?window.PF_AI_LAYERS():[],
   history:history.slice(-13,-1)
  })});
  if(response.ok)aiResult=await response.json();
  else if(response.status!==503){const error=await response.json().catch(()=>({detail:'AI request failed'}));throw new Error(error.detail||'AI request failed');}
  if(aiResult){
   if(aiResult.action)propose(aiResult.action,aiResult.reply||'Review this proposed change before applying it.');
   else say(aiResult.reply||'Please clarify the requested edit.');
   return;
  }
  const intent=parse(input);
  if(!intent){say('AI provider is not configured. Local command mode could not understand this instruction. Set AI_API_KEY and AI_MODEL on Render to enable natural-language editing.');return}
  propose(intent,'Local command mode · review this change before applying it.');
 }catch(error){say('AI edit failed: '+error.message+' No layer changes were applied.')}
 finally{send.disabled=false;send.textContent='Send';}
}
async function refreshProjectList(selectId=currentProjectId){const data=await memoryRequest('/api/projects');const select=$('pfAiProjectSelect');select.innerHTML='';(data.projects||[]).forEach(project=>{const option=document.createElement('option');option.value=project.id;option.textContent=project.title+' · '+project.event_count+' events';select.appendChild(option)});if(selectId&&[...select.options].some(option=>option.value===selectId))select.value=selectId}
async function createMemoryProject(){const project=await memoryRequest('/api/projects',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title:'PixelForge session · '+new Date().toLocaleString()})});currentProjectId=project.id;localStorage.setItem('pfActiveProjectId',currentProjectId);history.length=0;messages.innerHTML='';pendingAction=null;$('pfAiPending').classList.remove('open');await refreshProjectList(currentProjectId);memoryStatus('New local project memory created');say('New editing session started. Instructions and edit history will be saved automatically.');}
async function loadMemoryProject(projectId){if(!projectId)return;loadingProject=true;try{const project=await memoryRequest('/api/projects/'+encodeURIComponent(projectId));currentProjectId=project.id;localStorage.setItem('pfActiveProjectId',currentProjectId);history.length=0;messages.innerHTML='';pendingAction=null;$('pfAiPending').classList.remove('open');(project.events||[]).filter(event=>event.event_type==='chat_message'&&event.role).forEach(event=>{const node=document.createElement('div');node.className='pf-ai-msg '+event.role;node.textContent=event.content;messages.appendChild(node);history.push({role:event.role,text:event.content})});messages.scrollTop=messages.scrollHeight;if(project.state&&Array.isArray(project.state.layers)){savedProjectState=project.state;if(window.PF_CURRENT_DOCUMENT_NAME)window.PF_RESTORE_SAVED_LAYER_STATE(window.PF_CURRENT_DOCUMENT_NAME,document.getElementById('canvas')?.width||0,document.getElementById('canvas')?.height||0,window.PF_CURRENT_PAGE_INDEX||0)}else savedProjectState=null;await refreshProjectList(project.id);memoryStatus('Restored '+(project.events||[]).length+' history events · local database');}finally{loadingProject=false}}
$('pfAiProjectSelect').onchange=()=>loadMemoryProject($('pfAiProjectSelect').value).catch(error=>memoryStatus('Could not load project · '+error.message));
$('pfAiNewProject').onclick=()=>createMemoryProject().catch(error=>memoryStatus('Could not create project · '+error.message));
async function initializeProjectMemory(){try{const data=await memoryRequest('/api/projects');const saved=localStorage.getItem('pfActiveProjectId');if(saved&&(data.projects||[]).some(project=>project.id===saved)){await loadMemoryProject(saved)}else if(data.projects&&data.projects.length){await loadMemoryProject(data.projects[0].id)}else await createMemoryProject();}catch(error){memoryStatus('Project memory unavailable · '+error.message)}}
toggle.onclick=()=>{panel.classList.toggle('open');toggle.style.display=panel.classList.contains('open')?'none':'block';if(panel.classList.contains('open'))$('pfAiInput').focus()};
$('pfAiClose').onclick=()=>{panel.classList.remove('open');toggle.style.display='block'};
$('pfAiForm').addEventListener('submit',event=>{event.preventDefault();const value=$('pfAiInput').value.trim();if(!value)return;$('pfAiInput').value='';say(value,'user');execute(value)});
$('pfAiInput').addEventListener('keydown',event=>{if(event.key==='Enter'&&!event.shiftKey){event.preventDefault();$('pfAiForm').requestSubmit()}});
fetch('/api/health').then(r=>r.json()).then(info=>{
 const subtitle=panel.querySelector('header small');
 if(info.ai_edit_ready){subtitle.textContent='AI connected · Hindi / English / Hinglish';say('AI provider connected. Describe the document change you want.');}
 else{subtitle.textContent='Local commands · AI provider not configured';say('Local command mode is ready. Set AI_API_KEY and AI_MODEL in Render Environment to enable full conversational AI.');}
}).catch(()=>say('AI status could not be checked. Local command mode is available.'));
initializeProjectMemory();
window.PF_AI_CHAT_HISTORY=()=>history.slice();
window.PF_AI_ACTIVE_PROJECT=()=>currentProjectId;
})();