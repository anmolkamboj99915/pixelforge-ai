(() => {
'use strict';
if(document.getElementById('pfAiEdit'))return;
const style=document.createElement('style');
style.textContent=`
#pfAiEdit{position:fixed;right:18px;bottom:18px;width:min(370px,calc(100vw - 24px));height:min(610px,78vh);z-index:80;background:#141722;border:1px solid #45405f;border-radius:16px;box-shadow:0 22px 70px #000b;display:none;flex-direction:column;color:#f3f4f8;font:13px 'DM Sans',sans-serif;overflow:hidden}
#pfAiEdit.open{display:flex}#pfAiEdit header{padding:13px 15px;border-bottom:1px solid #303548;display:flex;justify-content:space-between;align-items:center;font-weight:700}
#pfAiEdit header small{display:block;color:#9298aa;font-weight:400;font-size:10px;margin-top:3px}
#pfAiMessages{padding:13px;overflow:auto;flex:1;display:flex;flex-direction:column;gap:9px}
.pf-ai-msg{max-width:92%;padding:9px 11px;border-radius:11px;line-height:1.5;white-space:pre-wrap;overflow-wrap:anywhere}
.pf-ai-msg.user{align-self:flex-end;background:#3b3263}.pf-ai-msg.assistant{align-self:flex-start;background:#202536;border:1px solid #34394b}
#pfAiForm{padding:11px;border-top:1px solid #303548;display:grid;grid-template-columns:1fr auto;gap:7px}
#pfAiInput{min-width:0;resize:none;min-height:42px;max-height:110px;background:#0d1019;color:#f3f4f8;border:1px solid #3a4054;border-radius:9px;padding:10px;font:inherit}
#pfAiForm button,#pfAiEdit button{background:#292343;color:#fff;border:1px solid #62528f;border-radius:8px;padding:8px 10px;cursor:pointer}
#pfAiHint{padding:0 13px 10px;color:#9298aa;font-size:10px;line-height:1.5}
#pfAiToggle{position:fixed;right:18px;bottom:18px;z-index:79;background:#6e55c5;color:white;border:1px solid #a58aff;border-radius:999px;padding:11px 16px;box-shadow:0 8px 24px #0008;cursor:pointer;font-weight:700}
`;
document.head.appendChild(style);
const toggle=document.createElement('button');toggle.id='pfAiToggle';toggle.textContent='✦ AI Edit Mode';document.body.appendChild(toggle);
const panel=document.createElement('section');panel.id='pfAiEdit';panel.innerHTML='<header><div>✦ AI EDIT MODE<small>Conversational layer editor · local commands</small></div><button id="pfAiClose" aria-label="Close">×</button></header><div id="pfAiMessages"></div><div id="pfAiHint">Works with editable OCR/text/table layers. Try: “Replace heading with Annual Report”, “make selected text 24 px”, “add a column”, “undo”.</div><form id="pfAiForm"><textarea id="pfAiInput" rows="2" placeholder="Describe the edit…"></textarea><button type="submit">Send</button></form>';
document.body.appendChild(panel);
const $=id=>document.getElementById(id),messages=$('pfAiMessages');
const history=[];
function say(text,role='assistant'){const node=document.createElement('div');node.className='pf-ai-msg '+role;node.textContent=text;messages.appendChild(node);messages.scrollTop=messages.scrollHeight;history.push({role,text});}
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
function execute(input){
 const intent=parse(input);
 if(!intent){say('I could not map that instruction to a safe layer edit. Try a specific command such as “replace selected text with Approved”, “set font size 20”, “align center”, “add a row”, or “undo”.');return}
 const result=window.PF_AI_EXEC?window.PF_AI_EXEC(intent):{ok:false,message:'Layer editor is not ready. Wait for the page to finish loading.'};
 say(result.message||'Done.');
}
toggle.onclick=()=>{panel.classList.toggle('open');toggle.style.display=panel.classList.contains('open')?'none':'block';if(panel.classList.contains('open'))$('pfAiInput').focus()};
$('pfAiClose').onclick=()=>{panel.classList.remove('open');toggle.style.display='block'};
$('pfAiForm').addEventListener('submit',event=>{event.preventDefault();const value=$('pfAiInput').value.trim();if(!value)return;$('pfAiInput').value='';say(value,'user');execute(value)});
$('pfAiInput').addEventListener('keydown',event=>{if(event.key==='Enter'&&!event.shiftKey){event.preventDefault();$('pfAiForm').requestSubmit()}});
say('AI Edit Mode is ready. Open a document, run Analyze Layout to create OCR layers, then describe an edit. Changes are applied to editable layers and can be undone.');
window.PF_AI_CHAT_HISTORY=()=>history.slice();
})();