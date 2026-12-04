(() => {
'use strict';
const canvas=document.getElementById('canvas'),stage=document.getElementById('stage');if(!canvas||!stage)return;
const $=id=>document.getElementById(id),imageCache=new Map(),state={items:[],active:null,selected:[],seq:0,undo:[],redo:[],cleanUndo:[],collapsedGroups:[]};
const backgroundUndo=[];let distributionPreview=null,layoutPresetPreview=null;
const css='#layerDock{position:static;width:auto;max-height:none;overflow:visible;z-index:auto;background:transparent;border:0;border-radius:0;box-shadow:none;padding:12px;color:#f3f4f8;font:12px sans-serif;display:none}#layerDock.open{display:block}#layerDock .layer-row.group-member{padding-left:22px}#layerDock .layer-row.multi-selected{outline:1px solid #6656a8}#layerDock .layer-row.base-layer{border-style:dashed;color:#b6bbca}#layerDock .layer-kind{font-size:9px;color:#9da4b8;white-space:nowrap}#layerDock .layer-name{font-size:11px}#layerDock .layer-row{min-height:42px}#layerDock .layer-thumb{width:34px;height:28px;flex:none;object-fit:contain;background:#0e1119;border:1px solid #34394b;border-radius:4px}#layerDock .group-header{background:#222638;font-weight:700}#layerDock .group-header .layer-name{color:#d8ccff}#layerDock .layer-row[draggable=true]{cursor:grab}#layerDock .layer-row.drag-over{border-color:#b4a1ff;background:#34304b}#layerDock .layer-row .layer-name{flex:1}#layerDock header{display:flex;justify-content:space-between;align-items:center;font-weight:700;margin-bottom:9px}#layerDock .layer-actions{display:grid;grid-template-columns:repeat(3,1fr);gap:5px;margin-bottom:9px}#layerDock button{font:11px sans-serif;padding:6px 7px;border:1px solid #383d50;border-radius:7px;background:#202435;color:#f3f4f8;cursor:pointer}#layerDock .layer-row{display:flex;gap:5px;align-items:center;padding:7px;border:1px solid #303548;border-radius:8px;margin:5px 0;background:#191d2a}#layerDock .layer-row.active{border-color:#9275ff;background:#29233f}#layerDock .layer-name{min-width:0;flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;cursor:pointer}#layerDock .muted{color:#9298aa;font-size:10px;line-height:1.5}#layerOverlay{position:fixed;inset:0;z-index:28;pointer-events:none}.pf-object{position:fixed;pointer-events:auto;min-width:18px;min-height:18px;outline:1px dashed transparent;cursor:move;user-select:none;touch-action:none;box-sizing:border-box}.pf-object.selected{outline:1px dashed #a88cff}.pf-object.multi-selected{outline:1px dashed #7dd3fc}#layerSelectionFrame{position:fixed;border:1px dashed #a88cff;box-sizing:border-box;pointer-events:none;z-index:2}#layerSelectionFrame .selection-handle{position:absolute;right:-7px;bottom:-7px;width:13px;height:13px;border:1px solid #fff;border-radius:2px;background:#a88cff;pointer-events:auto;touch-action:none;cursor:nwse-resize}.pf-object[contenteditable=true]{cursor:text;user-select:text;white-space:pre-wrap;outline:1px solid #a88cff}.pf-object img{width:100%;height:100%;object-fit:contain;pointer-events:none}.pf-marquee{border-radius:1px}';
const st=document.createElement('style');st.textContent=css;document.head.appendChild(st);
const dock=document.createElement('aside');dock.id='layerDock';dock.innerHTML='<header><span>LAYERS · OBJECT EDITOR</span><button id="layerClose">×</button></header><div class="layer-actions"><button id="layerGroup">Group selected</button><button id="layerUngroup">Ungroup</button><button id="layerRename">Rename</button></div><div class="layer-actions"><button id="layerAlignLeft">Align left</button><button id="layerAlignHCenter">Center H</button><button id="layerAlignRight">Align right</button><button id="layerAlignTop">Align top</button><button id="layerAlignVCenter">Center V</button><button id="layerAlignBottom">Align bottom</button></div><div class="layer-actions"><button id="layerDistributeH">Preview H gaps</button><button id="layerDistributeV">Preview V gaps</button><button id="layerDistributionApply" disabled>Apply spacing</button><button id="layerDistributionCancel" disabled>Cancel preview</button></div><div class="layer-actions"><button id="layerEqualWidth">Preview equal width</button><button id="layerEqualHeight">Preview equal height</button><button id="layerMatchSize">Preview match size</button><button id="layerMarginsH">Preview H margins</button><button id="layerMarginsV">Preview V margins</button></div><div class="layer-actions"><button id="layerCanvasLeft">Preview page left</button><button id="layerCanvasHCenter">Preview page center H</button><button id="layerCanvasRight">Preview page right</button><button id="layerCanvasTop">Preview page top</button><button id="layerCanvasVCenter">Preview page center V</button><button id="layerCanvasBottom">Preview page bottom</button></div><div class="layer-actions"><label class="muted">Outer margin (px) <input id="layerOuterMargin" type="number" min="0" max="2000" value="24" style="width:58px"></label><button id="layerPresetApply" disabled>Apply preset</button><button id="layerPresetCancel" disabled>Cancel preset</button></div><div class="layer-actions"><label class="muted">Responsive <select id="layerConstraintMode"><option value="fixed">Fixed margins</option><option value="proportional">Proportional position</option></select></label><label class="muted"><input id="layerConstraintScale" type="checkbox"> Scale dimensions too</label><button id="layerConstraintSet">Set constraints</button><button id="layerConstraintClear">Clear constraints</button></div><div class="layer-actions"><button id="layerConstraintPreview">Preview reflow</button><button id="layerConstraintApply" disabled>Apply reflow</button><button id="layerConstraintCancel" disabled>Cancel reflow</button></div><div class="layer-actions"><button id="layerReplaceBackground">Replace background</button><button id="layerUndoBackground">Undo background</button></div><div class="layer-actions"><button id="layerText">+ Text</button><button id="layerShape">+ Shape</button><button id="layerImage">+ Image</button></div><div class="layer-actions"><button id="layerTable">+ Table</button><button id="tableAddRow">+ Row</button><button id="tableAddCol">+ Column</button></div><div class="layer-actions"><button id="tableRemoveRow">− Last row</button><button id="tableRemoveCol">− Last column</button><button id="tableInsertRowAbove">Row ↑</button><button id="tableInsertRowBelow">Row ↓</button><button id="tableInsertColLeft">Col ←</button><button id="tableInsertColRight">Col →</button></div><div class="layer-actions"><button id="tableDeleteSelectedRow">Delete selected row</button><button id="tableDeleteSelectedCol">Delete selected column</button><button id="tableClearCells">Clear cells</button><button id="tableMergeRight">Merge →</button><button id="tableMergeDown">Merge ↓</button><button id="tableSplitCell">Split cell</button></div><div class="layer-actions"><label class="muted">Selected column width % <input id="tableColumnWidth" type="number" min="5" max="300" value="100" style="width:48px"></label><label class="muted">Selected row height % <input id="tableRowHeight" type="number" min="5" max="300" value="100" style="width:48px"></label></div><div class="layer-actions"><label class="muted">Font size <input id="layerFontSize" type="number" min="6" max="240" value="18" style="width:48px"></label><label class="muted">Text <input id="layerTextColor" type="color" value="#202020"></label><label class="muted">Align <select id="layerAlign"><option value="left">Left</option><option value="center">Center</option><option value="right">Right</option></select></label></div><div class="layer-actions"><label class="muted">Cell vertical <select id="tableVerticalAlign"><option value="top">Top</option><option value="middle">Middle</option><option value="bottom">Bottom</option></select></label><label class="muted"><input id="tableWrapText" type="checkbox" checked> Wrap cell text</label></div><div class="layer-actions"><button id="layerUp">↑ Up</button><button id="layerDown">↓ Down</button><button id="layerDuplicate">Duplicate</button></div><div class="layer-actions"><button id="layerUndo">Undo</button><button id="layerRedo">Redo</button><button id="layerSave">Save .pfx</button></div><div class="layer-actions"><button id="layerLoad">Open .pfx</button><button id="layerDelete">Delete</button><button id="layerExport">Export layers</button></div><div class="layer-actions"><button id="layerCleanText">Clean OCR text</button><button id="layerUndoClean">Undo clean</button></div><div id="layerRows"></div><p class="muted">Drag to move · double-click text to edit · drag corner to resize. Project file stores the page image and editable layers.</p><input id="layerImageInput" type="file" accept="image/*" hidden><input id="layerBackgroundInput" type="file" accept="image/*" hidden><input id="layerProjectInput" type="file" accept=".pfx,application/json" hidden>';const rightPanel=document.querySelector('.editor-layout>.right');
if(rightPanel){const section=document.createElement('section');section.className='panel-section layer-panel-section';section.style.padding='0';section.innerHTML='<div style="display:flex;align-items:center;justify-content:space-between;padding:10px 13px;border-bottom:1px solid var(--line-soft)"><strong style="font:700 10px Manrope,sans-serif;letter-spacing:1.2px;color:#dfe1eb">LAYERS</strong><button id="layerToggle" type="button" style="padding:5px 9px;font-size:11px">Show layers</button></div>';section.appendChild(dock);rightPanel.appendChild(section);}
else document.body.appendChild(dock);
const overlay=document.createElement('div');overlay.id='layerOverlay';document.body.appendChild(overlay);
const notify=m=>{const t=$('toast');if(t){t.textContent=m;t.style.display='block';setTimeout(()=>t.style.display='none',2400)}};
function snap(){state.undo.push(JSON.stringify(state.items));if(state.undo.length>40)state.undo.shift();state.redo=[]}
function rect(){return canvas.getBoundingClientRect()}
function add(type,p={}){snap();const o={id:'L'+(++state.seq),type,name:p.name||type+' '+state.seq,x:p.x??30,y:p.y??30,w:p.w??220,h:p.h??52,text:p.text??'Double-click to edit',color:p.color||'#202020',fontSize:p.fontSize||28,fill:p.fill||'#9275ff',background:p.background||'transparent',src:p.src||'',visible:true,locked:false,ocr:!!p.ocr,ocrRole:p.ocrRole||'',fontFamily:p.fontFamily||'Arial,sans-serif',fontWeight:p.fontWeight||'normal',alignment:p.alignment||'left',rows:p.rows||0,cols:p.cols||0,cells:Array.isArray(p.cells)?p.cells:[],colWidths:Array.isArray(p.colWidths)?p.colWidths:Array(p.cols||0).fill(1),rowHeights:Array.isArray(p.rowHeights)?p.rowHeights:Array(p.rows||0).fill(1),selectedCell:0,merges:Array.isArray(p.merges)?p.merges:[],gridColor:p.gridColor||'#777777',headerBackground:p.headerBackground||'#e9e5f5'};state.items.push(o);state.active=o.id;state.selected=[o.id];render();return o}
function render(){const r=rect();overlay.innerHTML='';state.items.forEach(o=>{if(!o.visible)return;const el=document.createElement('div');el.className='pf-object'+(o.id===state.active?' selected':'')+(state.selected.includes(o.id)?' multi-selected':'');el.dataset.layerId=o.id;el.style.left=(r.left+o.x*r.width/canvas.width)+'px';el.style.top=(r.top+o.y*r.height/canvas.height)+'px';el.style.width=(o.w*r.width/canvas.width)+'px';el.style.height=(o.h*r.height/canvas.height)+'px';if(o.type==='text'){el.textContent=o.text;el.style.color=o.color;el.style.background=o.background;el.style.fontSize=Math.max(8,o.fontSize*r.height/canvas.height)+'px';el.style.fontFamily=o.fontFamily;el.style.fontWeight=o.fontWeight;el.style.textAlign=o.alignment;el.style.lineHeight='1.15';el.style.whiteSpace='pre-wrap'}else if(o.type==='table'){el.style.display='grid';el.style.gridTemplateColumns=o.colWidths.map(v=>Math.max(.05,Number(v)||1)+'fr').join(' ');el.style.gridTemplateRows=o.rowHeights.map(v=>Math.max(.05,Number(v)||1)+'fr').join(' ');el.style.background=o.background;el.style.fontSize=Math.max(8,o.fontSize*r.height/canvas.height)+'px';o.cells.forEach((value,index)=>{const covered=(o.merges||[]).some(m=>{const dr=Math.floor(index/o.cols)-Math.floor(m.index/o.cols),dc=index%o.cols-m.index%o.cols;return dr>=0&&dr<(m.rowSpan||1)&&dc>=0&&dc<(m.colSpan||1)&&(dr>0||dc>0)});if(covered)return;const merge=(o.merges||[]).find(m=>m.index===index);const cell=document.createElement('div');cell.textContent=value;cell.contentEditable=String(!o.locked);if(merge){cell.style.gridColumn='span '+(merge.colSpan||1);cell.style.gridRow='span '+(merge.rowSpan||1)}cell.spellcheck=false;cell.style.cssText='border:1px solid '+o.gridColor+';padding:4px;min-width:0;min-height:0;overflow:hidden;display:flex;flex-direction:column;justify-content:'+(o.verticalAlign==='middle'?'center':o.verticalAlign==='bottom'?'flex-end':'flex-start')+';white-space:'+(o.wrap===false?'pre':'pre-wrap')+';overflow-wrap:'+(o.wrap===false?'normal':'anywhere')+';color:'+o.color+';font-family:'+o.fontFamily+';font-weight:'+(index<o.cols?'bold':'normal')+';text-align:'+o.alignment+';background:'+(index<o.cols?o.headerBackground:o.background);cell.style.outline=index===o.selectedCell?'2px solid #9275ff':'none';cell.addEventListener('pointerdown',event=>event.stopPropagation());cell.addEventListener('click',()=>{o.selectedCell=index;$('tableColumnWidth').value=Math.round((o.colWidths[index%o.cols]||1)*100);$('tableRowHeight').value=Math.round((o.rowHeights[Math.floor(index/o.cols)]||1)*100);el.querySelectorAll('div').forEach((node,i)=>node.style.outline=i===index?'2px solid #9275ff':'none')});cell.addEventListener('input',()=>{o.cells[index]=cell.textContent});cell.addEventListener('focus',()=>{snap();state.active=o.id;rows()});cell.addEventListener('blur',()=>{o.cells[index]=cell.textContent});el.appendChild(cell)})}else if(o.type==='image'){const im=document.createElement('img');im.src=o.src;el.appendChild(im)}else{el.style.border='2px solid '+o.fill;el.style.background=o.fill+'22'}el.addEventListener('pointerdown',e=>drag(e,o));el.addEventListener('dblclick',()=>{if(o.type==='text'&&!o.locked){el.contentEditable='true';el.focus();el.onblur=()=>{if(el.textContent!==o.text){snap();o.text=el.textContent}el.contentEditable='false';rows()}}});overlay.appendChild(el)});renderSelectionFrame();renderDistributionPreview();renderLayoutPresetPreview();renderResponsiveConstraintPreview();rows();if(typeof window.PF_PROJECT_STATE_CHANGED==='function')window.PF_PROJECT_STATE_CHANGED()}
function drawSnapGuides(guides,measurements=[]){
 overlay.querySelectorAll('.pf-snap-guide,.pf-spacing-indicator').forEach(node=>node.remove());
 const r=rect();
 guides.forEach(g=>{
  const line=document.createElement('div');line.className='pf-snap-guide';
  line.style.cssText='position:fixed;pointer-events:none;z-index:5;border-color:#36d7ff;border-style:dashed;opacity:.95';
  if(g.axis==='x'){line.style.left=(r.left+g.value*r.width/canvas.width)+'px';line.style.top=r.top+'px';line.style.height=r.height+'px';line.style.borderLeftWidth='1px'}
  else{line.style.top=(r.top+g.value*r.height/canvas.height)+'px';line.style.left=r.left+'px';line.style.width=r.width+'px';line.style.borderTopWidth='1px'}
  overlay.appendChild(line);
 });
 measurements.forEach(m=>{
  const line=document.createElement('div');line.className='pf-spacing-indicator';
  line.style.cssText='position:fixed;z-index:7;pointer-events:none;background:#f5c451;box-shadow:0 0 0 1px rgba(0,0,0,.25)';
  let labelX,labelY;
  if(m.axis==='x'){
   const x1=r.left+m.start*r.width/canvas.width,x2=r.left+m.end*r.width/canvas.width;
   const y=r.top+m.cross*r.height/canvas.height;
   line.style.left=Math.min(x1,x2)+'px';line.style.top=y+'px';line.style.width=Math.max(1,Math.abs(x2-x1))+'px';line.style.height='1px';
   labelX=(x1+x2)/2;labelY=y-15;
  }else{
   const y1=r.top+m.start*r.height/canvas.height,y2=r.top+m.end*r.height/canvas.height;
   const x=r.left+m.cross*r.width/canvas.width;
   line.style.left=x+'px';line.style.top=Math.min(y1,y2)+'px';line.style.height=Math.max(1,Math.abs(y2-y1))+'px';line.style.width='1px';
   labelX=x+5;labelY=(y1+y2)/2-8;
  }
  const label=document.createElement('span');label.textContent=Math.round(m.gap)+' px'+(m.equal?' · equal':'');
  label.style.cssText='position:fixed;left:'+labelX+'px;top:'+labelY+'px;padding:2px 5px;border-radius:3px;background:#332b17;color:#ffe39a;border:1px solid #9d792d;font:10px/1.2 sans-serif;white-space:nowrap;pointer-events:none;z-index:8';
  overlay.append(line,label);
 });
}
function snapGroupPosition(bounds,dx,dy,selectedIds,r){
 const thresholdX=8*canvas.width/Math.max(1,r.width),thresholdY=8*canvas.height/Math.max(1,r.height);
 const others=state.items.filter(o=>o.visible&&!selectedIds.has(o.id));
 const xTargets=[0,canvas.width/2,canvas.width,...others.flatMap(o=>[o.x,o.x+o.w/2,o.x+o.w])];
 const yTargets=[0,canvas.height/2,canvas.height,...others.flatMap(o=>[o.y,o.y+o.h/2,o.y+o.h])];
 const xEdges=[bounds.left+dx,(bounds.left+bounds.right)/2+dx,bounds.right+dx];
 const yEdges=[bounds.top+dy,(bounds.top+bounds.bottom)/2+dy,bounds.bottom+dy];
 let bestX=null,bestY=null;
 xEdges.forEach(v=>xTargets.forEach(t=>{const d=t-v;if(Math.abs(d)<=thresholdX&&(!bestX||Math.abs(d)<Math.abs(bestX.delta)))bestX={delta:d,value:t}}));
 yEdges.forEach(v=>yTargets.forEach(t=>{const d=t-v;if(Math.abs(d)<=thresholdY&&(!bestY||Math.abs(d)<Math.abs(bestY.delta)))bestY={delta:d,value:t}}));
 dx+=bestX?.delta||0;dy+=bestY?.delta||0;
 let moving={left:bounds.left+dx,right:bounds.right+dx,top:bounds.top+dy,bottom:bounds.bottom+dy};
 const verticalOverlap=o=>o.y< moving.bottom&&o.y+o.h>moving.top;
 const horizontalOverlap=o=>o.x<moving.right&&o.x+o.w>moving.left;
 const left=others.filter(o=>verticalOverlap(o)&&o.x+o.w<=moving.left).sort((a,b)=>(b.x+b.w)-(a.x+a.w))[0];
 const right=others.filter(o=>verticalOverlap(o)&&o.x>=moving.right).sort((a,b)=>a.x-b.x)[0];
 const top=others.filter(o=>horizontalOverlap(o)&&o.y+o.h<=moving.top).sort((a,b)=>(b.y+b.h)-(a.y+a.h))[0];
 const bottom=others.filter(o=>horizontalOverlap(o)&&o.y>=moving.bottom).sort((a,b)=>a.y-b.y)[0];
 let equalX=false,equalY=false;
 if(left&&right){
  const gapL=moving.left-(left.x+left.w),gapR=right.x-moving.right,correction=(gapR-gapL)/2;
  if(Math.abs(correction)<=thresholdX){dx+=correction;equalX=true}
 }
 if(top&&bottom){
  const gapT=moving.top-(top.y+top.h),gapB=bottom.y-moving.bottom,correction=(gapB-gapT)/2;
  if(Math.abs(correction)<=thresholdY){dy+=correction;equalY=true}
 }
 moving={left:bounds.left+dx,right:bounds.right+dx,top:bounds.top+dy,bottom:bounds.bottom+dy};
 const measurements=[];
 const currentLeft=others.filter(o=>o.y<moving.bottom&&o.y+o.h>moving.top&&o.x+o.w<=moving.left).sort((a,b)=>(b.x+b.w)-(a.x+a.w))[0];
 const currentRight=others.filter(o=>o.y<moving.bottom&&o.y+o.h>moving.top&&o.x>=moving.right).sort((a,b)=>a.x-b.x)[0];
 const currentTop=others.filter(o=>o.x<moving.right&&o.x+o.w>moving.left&&o.y+o.h<=moving.top).sort((a,b)=>(b.y+b.h)-(a.y+a.h))[0];
 const currentBottom=others.filter(o=>o.x<moving.right&&o.x+o.w>moving.left&&o.y>=moving.bottom).sort((a,b)=>a.y-b.y)[0];
 const crossX=(Math.max(moving.top,currentLeft?.y??moving.top,currentRight?.y??moving.top)+Math.min(moving.bottom,currentLeft?currentLeft.y+currentLeft.h:moving.bottom,currentRight?currentRight.y+currentRight.h:moving.bottom))/2;
 const crossY=(Math.max(moving.left,currentTop?.x??moving.left,currentBottom?.x??moving.left)+Math.min(moving.right,currentTop?currentTop.x+currentTop.w:moving.right,currentBottom?currentBottom.x+currentBottom.w:moving.right))/2;
 if(currentLeft)measurements.push({axis:'x',start:currentLeft.x+currentLeft.w,end:moving.left,gap:moving.left-currentLeft.x-currentLeft.w,cross:crossX,equal:equalX});
 if(currentRight)measurements.push({axis:'x',start:moving.right,end:currentRight.x,gap:currentRight.x-moving.right,cross:crossX,equal:equalX});
 if(currentTop)measurements.push({axis:'y',start:currentTop.y+currentTop.h,end:moving.top,gap:moving.top-currentTop.y-currentTop.h,cross:crossY,equal:equalY});
 if(currentBottom)measurements.push({axis:'y',start:moving.bottom,end:currentBottom.y,gap:currentBottom.y-moving.bottom,cross:crossY,equal:equalY});
 return {dx,dy,guides:[...(bestX?[{axis:'x',value:bestX.value}]:[]),...(bestY?[{axis:'y',value:bestY.value}]:[])],measurements};
}
function drag(e,o){
 if(e.target.isContentEditable||e.target.tagName==='SPAN')return;
 if(e.shiftKey||e.metaKey||e.ctrlKey){
  state.selected=state.selected.includes(o.id)?state.selected.filter(id=>id!==o.id):[...state.selected,o.id];
  if(state.selected.length)state.active=o.id===state.active?(state.selected.at(-1)||null):o.id;
 }else if(!state.selected.includes(o.id)){state.selected=[o.id];state.active=o.id}else state.active=o.id;
 render();
 if(!state.selected.includes(o.id)||o.locked)return;
 e.preventDefault();snap();
 const selected=state.items.filter(item=>state.selected.includes(item.id)&&!item.locked&&item.visible);
 const starts=selected.map(item=>({item,x:item.x,y:item.y}));
 const bounds=selectionBounds(),selectedIds=new Set(state.selected);
 const sx=e.clientX,sy=e.clientY,r=rect();
 const move=v=>{
  const rawDx=(v.clientX-sx)*canvas.width/r.width,rawDy=(v.clientY-sy)*canvas.height/r.height;
  const snapped=snapGroupPosition(bounds,rawDx,rawDy,selectedIds,r);
  starts.forEach(p=>{p.item.x=Math.max(0,Math.min(canvas.width-p.item.w,p.x+snapped.dx));p.item.y=Math.max(0,Math.min(canvas.height-p.item.h,p.y+snapped.dy))});
  render();drawSnapGuides(snapped.guides,snapped.measurements);
 };
 const up=()=>{window.removeEventListener('pointermove',move);drawSnapGuides([])};
 window.addEventListener('pointermove',move);window.addEventListener('pointerup',up,{once:true});
}

function selectionBounds(){
 const selected=state.items.filter(o=>state.selected.includes(o.id)&&o.visible);
 if(!selected.length)return null;
 return {items:selected,left:Math.min(...selected.map(o=>o.x)),top:Math.min(...selected.map(o=>o.y)),right:Math.max(...selected.map(o=>o.x+o.w)),bottom:Math.max(...selected.map(o=>o.y+o.h))};
}
function renderSelectionFrame(){
 const old=$('layerSelectionFrame');if(old)old.remove();
 const bounds=selectionBounds();if(!bounds||!canvas.width||!canvas.height)return;
 const r=rect(),frame=document.createElement('div');frame.id='layerSelectionFrame';
 frame.style.left=(r.left+bounds.left*r.width/canvas.width)+'px';
 frame.style.top=(r.top+bounds.top*r.height/canvas.height)+'px';
 frame.style.width=Math.max(1,(bounds.right-bounds.left)*r.width/canvas.width)+'px';
 frame.style.height=Math.max(1,(bounds.bottom-bounds.top)*r.height/canvas.height)+'px';
 if(bounds.items.length>1){const label=document.createElement('span');label.textContent=bounds.items.length+' selected';label.style.cssText='position:absolute;left:0;top:-19px;padding:2px 5px;background:#29233f;color:#e8ddff;border-radius:3px;font:10px sans-serif;white-space:nowrap';frame.appendChild(label)}
 const handle=document.createElement('span');handle.className='selection-handle';handle.title='Resize selected layers together';handle.addEventListener('pointerdown',resizeSelection);frame.appendChild(handle);overlay.appendChild(frame);
}
function resizeSelection(e){
 e.preventDefault();e.stopPropagation();const bounds=selectionBounds();if(!bounds)return;
 const selected=bounds.items.filter(o=>!o.locked);if(!selected.length)return;
 snap();const sx=e.clientX,sy=e.clientY,r=rect(),startW=Math.max(1,bounds.right-bounds.left),startH=Math.max(1,bounds.bottom-bounds.top);
 const starts=selected.map(item=>({item,x:item.x,y:item.y,w:item.w,h:item.h,fontSize:item.fontSize}));
 const move=v=>{
  const scaleX=Math.max(.05,(startW+(v.clientX-sx)*canvas.width/r.width)/startW);
  const scaleY=Math.max(.05,(startH+(v.clientY-sy)*canvas.height/r.height)/startH);
  starts.forEach(p=>{p.item.x=bounds.left+(p.x-bounds.left)*scaleX;p.item.y=bounds.top+(p.y-bounds.top)*scaleY;p.item.w=Math.max(12,p.w*scaleX);p.item.h=Math.max(12,p.h*scaleY);if(p.item.type==='text'||p.item.type==='table')p.item.fontSize=Math.max(6,p.fontSize*Math.min(scaleX,scaleY))});
  render();
 };
 const up=()=>window.removeEventListener('pointermove',move);
 window.addEventListener('pointermove',move);window.addEventListener('pointerup',up,{once:true});
}
function layerThumbnail(o){
 const img=document.createElement('img');img.className='layer-thumb';img.alt='';
 if(o.type==='image'&&o.src){img.src=o.src;return img}
 const preview=document.createElement('canvas');preview.width=68;preview.height=56;const c=preview.getContext('2d');c.fillStyle='#f4f4f6';c.fillRect(0,0,68,56);
 if(o.type==='text'){c.fillStyle=o.color||'#202020';c.font='bold 9px Arial';String(o.text||'Text').slice(0,28).split(/\s+/).slice(0,4).forEach((line,i)=>c.fillText(line,4,13+i*11))}
 else if(o.type==='shape'){c.fillStyle=o.fill||'#9275ff';c.fillRect(9,8,50,40)}
 else if(o.type==='table'){c.strokeStyle=o.gridColor||'#777';for(let x=0;x<=3;x++){c.beginPath();c.moveTo(x*22,0);c.lineTo(x*22,56);c.stroke()}for(let y=0;y<=3;y++){c.beginPath();c.moveTo(0,y*18);c.lineTo(68,y*18);c.stroke()}}
 img.src=preview.toDataURL('image/png');return img
}
function rows(){
 const root=$('layerRows');root.innerHTML='';syncTextControls();
 const base=document.createElement('div');base.className='layer-row base-layer';const bgThumb=document.createElement('canvas');bgThumb.className='layer-thumb';bgThumb.width=68;bgThumb.height=56;
 if(canvas.width&&canvas.height){const c=bgThumb.getContext('2d'),scale=Math.min(68/canvas.width,56/canvas.height);c.drawImage(canvas,(68-canvas.width*scale)/2,(56-canvas.height*scale)/2,canvas.width*scale,canvas.height*scale)}
 const baseName=document.createElement('span');baseName.className='layer-name';baseName.textContent='Background · source image';const baseVis=document.createElement('button');baseVis.textContent=canvas.style.opacity==='0'?'○':'◉';baseVis.title='Show/hide source image';baseVis.onclick=()=>{canvas.style.opacity=canvas.style.opacity==='0'?'1':'0';baseVis.textContent=canvas.style.opacity==='0'?'○':'◉'};const baseLock=document.createElement('button');baseLock.textContent='🔒';baseLock.title='Background is fixed';base.append(bgThumb,baseName,baseVis,baseLock);root.appendChild(base);
 const groups=new Map();state.items.forEach(o=>{if(o.groupId){if(!groups.has(o.groupId))groups.set(o.groupId,[]);groups.get(o.groupId).push(o)}});
 const renderedGroups=new Set(),makeButton=(txt,fn,title)=>{const b=document.createElement('button');b.textContent=txt;b.title=title||'';b.onclick=fn;return b};
 const makeLayerRow=o=>{
  const row=document.createElement('div');row.className='layer-row'+(o.id===state.active?' active':'')+(state.selected.includes(o.id)?' multi-selected':'')+(o.groupId?' group-member':'');row.draggable=!o.locked;row.dataset.layerId=o.id;
  row.addEventListener('dragstart',e=>{e.dataTransfer.setData('text/plain',o.id);e.dataTransfer.effectAllowed='move'});
  row.addEventListener('dragover',e=>{e.preventDefault();row.classList.add('drag-over')});row.addEventListener('dragleave',()=>row.classList.remove('drag-over'));
  row.addEventListener('drop',e=>{e.preventDefault();row.classList.remove('drag-over');const from=e.dataTransfer.getData('text/plain'),to=o.id;if(!from||from===to)return;const moving=state.items.find(x=>x.id===from);if(!moving||moving.locked)return;snap();state.items=state.items.filter(x=>x.id!==from);const target=state.items.findIndex(x=>x.id===to);state.items.splice(target<0?state.items.length:target,0,moving);state.active=moving.id;state.selected=[moving.id];render()});
  const n=document.createElement('span');n.className='layer-name';n.textContent=o.name+(o.ocr?' · OCR':'');n.title='Click to select · Shift-click to multi-select';n.onclick=e=>{if(e.shiftKey){state.selected=state.selected.includes(o.id)?state.selected.filter(id=>id!==o.id):[...state.selected,o.id];state.active=o.id}else{state.active=o.id;state.selected=[o.id]}render()};
  const kind=document.createElement('span');kind.className='layer-kind';kind.textContent=o.type==='image'?'IMAGE':o.type==='shape'?'SHAPE':o.type==='table'?'TABLE':'TEXT';
  row.append(layerThumbnail(o),n,kind,makeButton(o.visible?'◉':'○',()=>{snap();o.visible=!o.visible;render()},'Toggle visibility'),makeButton(o.locked?'🔒':'◇',()=>{snap();o.locked=!o.locked;render()},'Toggle lock'),makeButton('×',()=>{if(o.locked)return notify('Unlock this layer before deleting');snap();state.items=state.items.filter(x=>x!==o);state.selected=state.selected.filter(id=>id!==o.id);if(state.active===o.id)state.active=state.items.at(-1)?.id||null;render()},'Delete layer'));return row
 };
 [...state.items].reverse().forEach(o=>{
  if(o.groupId){if(renderedGroups.has(o.groupId))return;renderedGroups.add(o.groupId);const members=groups.get(o.groupId)||[],header=document.createElement('div'),collapsed=state.collapsedGroups.includes(o.groupId);header.className='layer-row group-header';header.append(makeButton(collapsed?'▸':'▾',()=>{state.collapsedGroups=collapsed?state.collapsedGroups.filter(id=>id!==o.groupId):[...state.collapsedGroups,o.groupId];rows()},'Collapse or expand group'));const label=document.createElement('span');label.className='layer-name';label.textContent=o.groupName||'Layer group';const count=document.createElement('span');count.className='layer-kind';count.textContent=String(members.length);header.append(label,count);root.appendChild(header);if(!collapsed)members.slice().reverse().forEach(member=>root.appendChild(makeLayerRow(member)))
  }else root.appendChild(makeLayerRow(o))
 });
}
const active=()=>state.items.find(o=>o.id===state.active);
function addTableRow(){const o=active();if(!o||o.type!=='table')return notify('Select a table layer first');snap();o.merges=[];o.cells.push(...Array(o.cols).fill(''));o.rowHeights.push(1);o.rows++;render()}
function addTableColumn(){const o=active();if(!o||o.type!=='table')return notify('Select a table layer first');snap();o.merges=[];for(let row=o.rows-1;row>=0;row--)o.cells.splice((row+1)*o.cols,0,'');o.colWidths.push(1);o.cols++;render()}
function removeTableRow(){const o=active();if(!o||o.type!=='table')return notify('Select a table layer first');if(o.rows<=1)return notify('A table must keep at least one row');snap();o.merges=[];o.cells.splice((o.rows-1)*o.cols,o.cols);o.rowHeights.pop();o.rows--;render()}
function removeTableColumn(){const o=active();if(!o||o.type!=='table')return notify('Select a table layer first');if(o.cols<=1)return notify('A table must keep at least one column');snap();o.merges=[];for(let row=o.rows-1;row>=0;row--)o.cells.splice(row*o.cols+o.cols-1,1);o.colWidths.pop();o.cols--;render()}
function insertTableRow(after){const o=active();if(!o||o.type!=='table')return notify('Select a table layer first');const row=Math.floor((o.selectedCell||0)/o.cols)+(after?1:0);snap();o.merges=[];o.cells.splice(row*o.cols,0,...Array(o.cols).fill(''));o.rowHeights.splice(row,0,1);o.rows++;o.selectedCell=row*o.cols;render()}
function insertTableColumn(after){const o=active();if(!o||o.type!=='table')return notify('Select a table layer first');const col=(o.selectedCell||0)%o.cols+(after?1:0);snap();o.merges=[];for(let row=o.rows-1;row>=0;row--)o.cells.splice(row*o.cols+col,0,'');o.colWidths.splice(col,0,1);o.cols++;o.selectedCell=col;render()}
function deleteSelectedTableRow(){const o=active();if(!o||o.type!=='table')return notify('Select a table layer first');if(o.rows<=1)return notify('A table must keep at least one row');const row=Math.floor((o.selectedCell||0)/o.cols);snap();o.merges=[];o.cells.splice(row*o.cols,o.cols);o.rowHeights.splice(row,1);o.rows--;o.selectedCell=Math.min(row,o.rows-1)*o.cols;render()}
function deleteSelectedTableColumn(){const o=active();if(!o||o.type!=='table')return notify('Select a table layer first');if(o.cols<=1)return notify('A table must keep at least one column');const col=(o.selectedCell||0)%o.cols;snap();o.merges=[];for(let row=o.rows-1;row>=0;row--)o.cells.splice(row*o.cols+col,1);o.colWidths.splice(col,1);o.cols--;o.selectedCell=Math.floor((o.selectedCell||0)/ (o.cols+1))*o.cols+Math.min(col,o.cols-1);render()}
function clearTableCells(){const o=active();if(!o||o.type!=='table')return notify('Select a table layer first');if(!window.confirm('Clear all text from this table?'))return;snap();o.cells=Array(o.rows*o.cols).fill('');render()}
function mergeSelectedRight(){const o=active();if(!o||o.type!=='table')return notify('Select a table layer first');const index=o.selectedCell||0,col=index%o.cols;if(col>=o.cols-1)return notify('Select a cell that has a cell to its right');o.merges=o.merges||[];if(o.merges.some(m=>index>=m.index&&index<m.index+m.colSpan)||o.merges.some(m=>m.index===index+1)||o.merges.some(m=>index+1>m.index&&index+1<m.index+m.colSpan))return notify('Split the existing merged cell first');snap();const right=o.cells[index+1]||'';if(right)o.cells[index]=(o.cells[index]||'')+'\n'+right;o.cells[index+1]='';o.merges.push({index,colSpan:2});render()}
function mergeSelectedDown(){const o=active();if(!o||o.type!=='table')return notify('Select a table layer first');const index=o.selectedCell||0;if(Math.floor(index/o.cols)>=o.rows-1)return notify('Select a cell that has a cell below it');o.merges=o.merges||[];const below=index+o.cols;if(o.merges.some(m=>index>=m.index&&index<m.index+(m.rowSpan||1)*o.cols&&Math.floor((index-m.index)/o.cols)<(m.rowSpan||1))||o.merges.some(m=>m.index===below||below>m.index&&below<m.index+(m.rowSpan||1)*o.cols))return notify('Split the existing merged cell first');snap();const text=o.cells[below]||'';if(text)o.cells[index]=(o.cells[index]||'')+'\n'+text;o.cells[below]='';o.merges.push({index,rowSpan:2,colSpan:1});render()}
function splitSelectedCell(){const o=active();if(!o||o.type!=='table')return notify('Select a table layer first');const index=o.selectedCell||0;const merge=(o.merges||[]).find(m=>m.index===index);if(!merge)return notify('Selected cell is not merged');snap();o.merges=o.merges.filter(m=>m!==merge);render()}
function syncTextControls(){const o=active();if(!o)return;if(o.type==='text'||o.type==='table'){$('layerFontSize').value=o.fontSize;$('layerTextColor').value=o.color;$('layerAlign').value=o.alignment}if(o.type==='table'){$('tableVerticalAlign').value=o.verticalAlign||'top';$('tableWrapText').checked=o.wrap!==false}}
$('layerTable').onclick=()=>{if(!canvas.width)return;const rows=3,cols=3;add('table',{name:'Editable table',x:30,y:30,w:Math.min(520,canvas.width-60),h:Math.min(240,canvas.height-60),rows,cols,cells:['Header 1','Header 2','Header 3','Cell 1','Cell 2','Cell 3','Cell 4','Cell 5','Cell 6'],fontSize:18,color:'#202020',background:'#ffffff',headerBackground:'#e9e5f5',gridColor:'#777777',alignment:'left'})};
$('tableAddRow').onclick=addTableRow;$('tableAddCol').onclick=addTableColumn;$('tableRemoveRow').onclick=removeTableRow;$('tableRemoveCol').onclick=removeTableColumn;$('tableClearCells').onclick=clearTableCells;$('tableMergeRight').onclick=mergeSelectedRight;$('tableMergeDown').onclick=mergeSelectedDown;$('tableSplitCell').onclick=splitSelectedCell;$('tableInsertRowAbove').onclick=()=>insertTableRow(false);$('tableInsertRowBelow').onclick=()=>insertTableRow(true);$('tableInsertColLeft').onclick=()=>insertTableColumn(false);$('tableInsertColRight').onclick=()=>insertTableColumn(true);$('tableDeleteSelectedRow').onclick=deleteSelectedTableRow;$('tableDeleteSelectedCol').onclick=deleteSelectedTableColumn;$('tableVerticalAlign').onchange=()=>{const o=active();if(!o||o.type!=='table')return notify('Select a table layer first');snap();o.verticalAlign=$('tableVerticalAlign').value;render()};$('tableWrapText').onchange=()=>{const o=active();if(!o||o.type!=='table')return notify('Select a table layer first');snap();o.wrap=$('tableWrapText').checked;render()};
$('tableColumnWidth').onchange=()=>{const o=active();if(!o||o.type!=='table')return notify('Select a table layer first');const col=(o.selectedCell||0)%o.cols;snap();o.colWidths[col]=Math.max(5,Math.min(300,Number($('tableColumnWidth').value)||100))/100;render()};
$('tableRowHeight').onchange=()=>{const o=active();if(!o||o.type!=='table')return notify('Select a table layer first');const row=Math.floor((o.selectedCell||0)/o.cols);snap();o.rowHeights[row]=Math.max(5,Math.min(300,Number($('tableRowHeight').value)||100))/100;render()};
$('layerFontSize').onchange=()=>{const o=active();if(!o||!['text','table'].includes(o.type))return; snap();o.fontSize=Math.max(6,Math.min(240,Number($('layerFontSize').value)||18));render()};
$('layerTextColor').onchange=()=>{const o=active();if(!o||!['text','table'].includes(o.type))return;snap();o.color=$('layerTextColor').value;render()};
$('layerAlign').onchange=()=>{const o=active();if(!o||!['text','table'].includes(o.type))return;snap();o.alignment=$('layerAlign').value;render()};
const layerToggle=$('layerToggle');if(layerToggle)layerToggle.onclick=()=>{dock.classList.toggle('open');layerToggle.textContent=dock.classList.contains('open')?'Hide layers':'Show layers'};$('layerClose').onclick=()=>{dock.classList.remove('open');if(layerToggle)layerToggle.textContent='Show layers'};
function selectedMovable(){
 const list=state.items.filter(o=>state.selected.includes(o.id)&&o.visible&&!o.locked);
 if(list.length<2)notify('Select at least two visible, unlocked layers');return list;
}
function alignSelection(mode){
 const list=selectedMovable();if(list.length<2)return;
 const left=Math.min(...list.map(o=>o.x)),right=Math.max(...list.map(o=>o.x+o.w));
 const top=Math.min(...list.map(o=>o.y)),bottom=Math.max(...list.map(o=>o.y+o.h));
 snap();list.forEach(o=>{
  if(mode==='left')o.x=left;
  else if(mode==='hcenter')o.x=(left+right-o.w)/2;
  else if(mode==='right')o.x=right-o.w;
  else if(mode==='top')o.y=top;
  else if(mode==='vcenter')o.y=(top+bottom-o.h)/2;
  else if(mode==='bottom')o.y=bottom-o.h;
 });
 render();notify('Selected layers aligned');
}
function buildDistributionPreview(axis){
 const list=selectedMovable();if(list.length<3){if(list.length)notify('Spacing preview requires at least three visible, unlocked layers');return null}
 const horizontal=axis==='h',sorted=list.slice().sort((a,b)=>horizontal?a.x-b.x:a.y-b.y);
 const first=sorted[0],last=sorted[sorted.length-1];
 const start=horizontal?first.x:first.y,end=horizontal?(last.x+last.w):(last.y+last.h);
 const total=sorted.reduce((sum,o)=>sum+(horizontal?o.w:o.h),0),gap=(end-start-total)/(sorted.length-1);
 if(gap<0){notify('Objects are too large to fit without overlap; spacing preview cancelled');return null}
 let cursor=start;
 const positions=sorted.map(o=>{
  const position={id:o.id,x:horizontal?cursor:o.x,y:horizontal?o.y:cursor};
  cursor+=(horizontal?o.w:o.h)+gap;
  return position;
 });
 return {axis,horizontal,gap,positions,ids:sorted.map(o=>o.id),createdAt:Date.now()};
}
function previewDistribution(axis){
 layoutPresetPreview=null;responsiveConstraintPreview=null;
 const preview=buildDistributionPreview(axis);
 if(!preview){distributionPreview=null;render();return}
 distributionPreview=preview;
 render();
 notify((preview.horizontal?'Horizontal':'Vertical')+' equal-gap preview ready · '+Math.round(preview.gap*100)/100+' px gap');
}
function renderDistributionPreview(){
 const apply=$('layerDistributionApply'),cancel=$('layerDistributionCancel');
 if(apply)apply.disabled=!distributionPreview;if(cancel)cancel.disabled=!distributionPreview;
 if(!distributionPreview)return;
 const r=rect(),items=new Map(state.items.map(o=>[o.id,o]));
 const badge=document.createElement('div');
 badge.className='pf-distribution-preview-badge';
 badge.textContent=(distributionPreview.horizontal?'HORIZONTAL':'VERTICAL')+' SPACING PREVIEW · '+(Math.round(distributionPreview.gap*100)/100)+' px gap';
 badge.style.cssText='position:fixed;left:'+Math.max(8,r.left+8)+'px;top:'+Math.max(8,r.top+8)+'px;padding:5px 8px;background:#332b17;color:#ffe39a;border:1px solid #9d792d;border-radius:4px;font:11px sans-serif;z-index:12;pointer-events:none';
 overlay.appendChild(badge);
 distributionPreview.positions.forEach(p=>{
  const o=items.get(p.id);if(!o)return;
  const ghost=document.createElement('div');ghost.className='pf-distribution-preview-object';
  ghost.style.cssText='position:fixed;left:'+(r.left+p.x*r.width/canvas.width)+'px;top:'+(r.top+p.y*r.height/canvas.height)+'px;width:'+(o.w*r.width/canvas.width)+'px;height:'+(o.h*r.height/canvas.height)+'px;border:2px dashed #f5c451;background:rgba(245,196,81,.10);box-sizing:border-box;pointer-events:none;z-index:10';
  overlay.appendChild(ghost);
 });
}
function applyDistributionPreview(){
 if(!distributionPreview)return notify('Create a spacing preview first');
 const p=distributionPreview,selected=new Set(state.selected);
 if(p.ids.some(id=>!selected.has(id))||p.ids.some(id=>!state.items.some(o=>o.id===id&&!o.locked&&o.visible))){
  distributionPreview=null;render();return notify('Selection changed; create a new spacing preview');
 }
 snap();
 p.positions.forEach(pos=>{const o=state.items.find(item=>item.id===pos.id);if(o){o.x=pos.x;o.y=pos.y}});
 distributionPreview=null;render();
 notify((p.horizontal?'Horizontal':'Vertical')+' spacing applied · '+Math.round(p.gap*100)/100+' px gaps');
}
function cancelDistributionPreview(){
 if(!distributionPreview)return;
 distributionPreview=null;render();notify('Spacing preview cancelled');
}
function buildLayoutPresetPreview(mode){
 const list=selectedMovable();if(list.length<2)return null;
 const reference=list.find(o=>o.id===state.active)||list[0];
 const positions=list.map(o=>({id:o.id,x:o.x,y:o.y,w:o.w,h:o.h}));
 if(mode.startsWith('canvas-')){
  positions.forEach(p=>{
   if(mode==='canvas-left')p.x=0;
   else if(mode==='canvas-hcenter')p.x=(canvas.width-p.w)/2;
   else if(mode==='canvas-right')p.x=canvas.width-p.w;
   else if(mode==='canvas-top')p.y=0;
   else if(mode==='canvas-vcenter')p.y=(canvas.height-p.h)/2;
   else if(mode==='canvas-bottom')p.y=canvas.height-p.h;
  });
 }else if(mode==='width'||mode==='height'||mode==='size'){
  positions.forEach(p=>{
   const targetW=mode==='height'?p.w:reference.w;
   const targetH=mode==='width'?p.h:reference.h;
   const centerX=p.x+p.w/2,centerY=p.y+p.h/2;
   p.w=Math.max(12,Math.min(canvas.width,targetW));
   p.h=Math.max(12,Math.min(canvas.height,targetH));
   p.x=Math.max(0,Math.min(canvas.width-p.w,centerX-p.w/2));
   p.y=Math.max(0,Math.min(canvas.height-p.h,centerY-p.h/2));
  });
 }else{
  const horizontal=mode==='margin-h',margin=Math.max(0,Math.min(2000,Number($('layerOuterMargin').value)||0));
  const sorted=positions.slice().sort((a,b)=>horizontal?a.x-b.x:a.y-b.y);
  const total=sorted.reduce((sum,p)=>sum+(horizontal?p.w:p.h),0);
  const available=(horizontal?canvas.width:canvas.height)-2*margin;
  const gap=(available-total)/(sorted.length-1);
  if(gap<0){notify('Objects do not fit inside the requested outer margins');return null}
  let cursor=margin;
  sorted.forEach(p=>{if(horizontal)p.x=cursor;else p.y=cursor;cursor+=(horizontal?p.w:p.h)+gap});
  return {mode,ids:list.map(o=>o.id),positions:sorted.map(({id,x,y,w,h})=>({id,x,y,w,h})),gap,margin};
 }
 return {mode,ids:list.map(o=>o.id),positions};
}
let responsiveConstraintPreview=null;
let lastCanvasSize={width:canvas.width,height:canvas.height};
function constraintTargets(){
 return state.items.filter(o=>state.selected.includes(o.id)&&o.visible&&!o.locked);
}
function setResponsiveConstraints(){
 const targets=constraintTargets();if(!targets.length)return notify('Select at least one visible, unlocked object');
 const left=Math.min(...targets.map(o=>o.x)),top=Math.min(...targets.map(o=>o.y));
 const right=Math.max(...targets.map(o=>o.x+o.w)),bottom=Math.max(...targets.map(o=>o.y+o.h));
 const mode=$('layerConstraintMode').value==='proportional'?'proportional':'fixed';
 const scale=!!$('layerConstraintScale').checked;
 const id='RC'+Date.now().toString(36)+Math.random().toString(36).slice(2,7);
 const constraint={id,mode,scale,baseWidth:canvas.width,baseHeight:canvas.height,
  anchorX:(left+right)/2<=canvas.width/2?'left':'right',
  anchorY:(top+bottom/1)/2<=canvas.height/2?'top':'bottom',
  marginLeft:left,marginRight:canvas.width-right,marginTop:top,marginBottom:canvas.height-bottom,
  xRatio:left/Math.max(1,canvas.width),yRatio:top/Math.max(1,canvas.height),
  items:targets.map(o=>({id:o.id,x:o.x,y:o.y,w:o.w,h:o.h}))};
 const previousIds=new Set(targets.map(o=>o.responsiveConstraint?.id).filter(Boolean));
 snap();
 if(previousIds.size)state.items.forEach(o=>{if(previousIds.has(o.responsiveConstraint?.id))delete o.responsiveConstraint});
 targets.forEach(o=>{o.responsiveConstraint=JSON.parse(JSON.stringify(constraint))});
 responsiveConstraintPreview=null;distributionPreview=null;layoutPresetPreview=null;render();notify('Responsive constraints saved for '+targets.length+' object(s)');
}
function clearResponsiveConstraints(){
 const targets=state.items.filter(o=>state.selected.includes(o.id)&&o.responsiveConstraint);
 if(!targets.length)return notify('Selected objects have no responsive constraints');
 const ids=new Set(targets.map(o=>o.responsiveConstraint.id));
 snap();state.items.forEach(o=>{if(ids.has(o.responsiveConstraint?.id))delete o.responsiveConstraint});
 responsiveConstraintPreview=null;render();notify('Responsive constraints cleared');
}
function buildResponsiveConstraintPreview(width=canvas.width,height=canvas.height){
 if(!(width>0&&height>0))return null;
 const groups=new Map();
 state.items.forEach(o=>{const c=o.responsiveConstraint;if(c?.id&&!groups.has(c.id))groups.set(c.id,c)});
 const positions=[],constraintIds=[];
 groups.forEach(c=>{
  const members=(c.items||[]).filter(p=>state.items.some(o=>o.id===p.id&&o.visible&&!o.locked));
  if(!members.length)return;
  const baseLeft=Math.min(...c.items.map(p=>p.x)),baseTop=Math.min(...c.items.map(p=>p.y));
  const baseRight=Math.max(...c.items.map(p=>p.x+p.w)),baseBottom=Math.max(...c.items.map(p=>p.y+p.h));
  const baseGroupW=baseRight-baseLeft,baseGroupH=baseBottom-baseTop;
  const sx=c.scale?width/Math.max(1,c.baseWidth):1,sy=c.scale?height/Math.max(1,c.baseHeight):1;
  const groupW=baseGroupW*sx,groupH=baseGroupH*sy;
  let groupLeft=c.mode==='proportional'?c.xRatio*width:(c.anchorX==='right'?width-c.marginRight-groupW:c.marginLeft);
  let groupTop=c.mode==='proportional'?c.yRatio*height:(c.anchorY==='bottom'?height-c.marginBottom-groupH:c.marginTop);
  groupLeft=Math.max(0,Math.min(Math.max(0,width-groupW),groupLeft));
  groupTop=Math.max(0,Math.min(Math.max(0,height-groupH),groupTop));
  members.forEach(p=>positions.push({id:p.id,
   x:groupLeft+(p.x-baseLeft)*sx,y:groupTop+(p.y-baseTop)*sy,
   w:p.w*sx,h:p.h*sy}));
  constraintIds.push(c.id);
 });
 return positions.length?{width,height,positions,ids:positions.map(p=>p.id),constraintIds}:null;
}
function previewResponsiveConstraints(){
 distributionPreview=null;layoutPresetPreview=null;
 const preview=buildResponsiveConstraintPreview();
 if(!preview)return notify('No active responsive constraints found');
 responsiveConstraintPreview=preview;render();notify('Responsive reflow preview ready');
}
function renderResponsiveConstraintPreview(){
 const apply=$('layerConstraintApply'),cancel=$('layerConstraintCancel');
 if(apply)apply.disabled=!responsiveConstraintPreview;if(cancel)cancel.disabled=!responsiveConstraintPreview;
 if(!responsiveConstraintPreview)return;
 const r=rect(),items=new Map(state.items.map(o=>[o.id,o]));
 const badge=document.createElement('div');badge.className='pf-responsive-constraint-badge';
 badge.textContent='RESPONSIVE REFLOW PREVIEW · '+responsiveConstraintPreview.width+' × '+responsiveConstraintPreview.height;
 badge.style.cssText='position:fixed;left:'+Math.max(8,r.left+8)+'px;top:'+Math.max(74,r.top+74)+'px;padding:5px 8px;background:#172c3b;color:#b9e8ff;border:1px solid #3985a9;border-radius:4px;font:11px sans-serif;z-index:14;pointer-events:none';
 overlay.appendChild(badge);
 responsiveConstraintPreview.positions.forEach(p=>{
  if(!items.has(p.id))return;
  const ghost=document.createElement('div');ghost.className='pf-responsive-constraint-object';
  ghost.style.cssText='position:fixed;left:'+(r.left+p.x*r.width/canvas.width)+'px;top:'+(r.top+p.y*r.height/canvas.height)+'px;width:'+(p.w*r.width/canvas.width)+'px;height:'+(p.h*r.height/canvas.height)+'px;border:2px dashed #67d6a5;background:rgba(103,214,165,.12);box-sizing:border-box;pointer-events:none;z-index:13';
  overlay.appendChild(ghost);
 });
}
function applyResponsiveConstraints(){
 if(!responsiveConstraintPreview)return notify('Create a responsive reflow preview first');
 const p=responsiveConstraintPreview,valid=p.positions.every(pos=>state.items.some(o=>o.id===pos.id&&o.visible&&!o.locked));
 if(!valid){responsiveConstraintPreview=null;render();return notify('A constrained object is now hidden, locked or missing; preview again')}
 snap();p.positions.forEach(pos=>{const o=state.items.find(item=>item.id===pos.id);if(o){o.x=pos.x;o.y=pos.y;if(o.responsiveConstraint?.scale){o.w=pos.w;o.h=pos.h}}});
 responsiveConstraintPreview=null;render();notify('Responsive reflow applied · one undo step created');
}
function cancelResponsiveConstraints(){
 if(!responsiveConstraintPreview)return;
 responsiveConstraintPreview=null;render();notify('Responsive reflow preview cancelled');
}
function detectResponsiveCanvasResize(){
 const width=canvas.width,height=canvas.height;
 if(!width||!height){lastCanvasSize={width,height};return}
 if(width===lastCanvasSize.width&&height===lastCanvasSize.height)return;
 lastCanvasSize={width,height};
 const preview=buildResponsiveConstraintPreview(width,height);
 if(preview){distributionPreview=null;layoutPresetPreview=null;responsiveConstraintPreview=preview;render();notify('Canvas size changed · review responsive reflow')}
}
$('layerConstraintSet').onclick=setResponsiveConstraints;
$('layerConstraintClear').onclick=clearResponsiveConstraints;
$('layerConstraintPreview').onclick=previewResponsiveConstraints;
$('layerConstraintApply').onclick=applyResponsiveConstraints;
$('layerConstraintCancel').onclick=cancelResponsiveConstraints;
function previewLayoutPreset(mode){
 distributionPreview=null;responsiveConstraintPreview=null;
 const preview=buildLayoutPresetPreview(mode);
 if(!preview){layoutPresetPreview=null;render();return}
 layoutPresetPreview=preview;render();
 const labels={width:'Equal width',height:'Equal height',size:'Matching dimensions','margin-h':'Horizontal margins','margin-v':'Vertical margins','canvas-left':'Page left','canvas-hcenter':'Page horizontal centre','canvas-right':'Page right','canvas-top':'Page top','canvas-vcenter':'Page vertical centre','canvas-bottom':'Page bottom'};
 notify(labels[mode]+' preview ready');
}
function renderLayoutPresetPreview(){
 const apply=$('layerPresetApply'),cancel=$('layerPresetCancel');
 if(apply)apply.disabled=!layoutPresetPreview;if(cancel)cancel.disabled=!layoutPresetPreview;
 if(!layoutPresetPreview)return;
 const r=rect(),items=new Map(state.items.map(o=>[o.id,o]));
 const badge=document.createElement('div');badge.className='pf-layout-preset-badge';
 const labels={width:'EQUAL WIDTH',height:'EQUAL HEIGHT',size:'MATCHING DIMENSIONS','margin-h':'HORIZONTAL MARGINS','margin-v':'VERTICAL MARGINS','canvas-left':'PAGE LEFT','canvas-hcenter':'PAGE HORIZONTAL CENTRE','canvas-right':'PAGE RIGHT','canvas-top':'PAGE TOP','canvas-vcenter':'PAGE VERTICAL CENTRE','canvas-bottom':'PAGE BOTTOM'};
 badge.textContent=labels[layoutPresetPreview.mode]+' PREVIEW'+(Number.isFinite(layoutPresetPreview.gap)?' · '+Math.round(layoutPresetPreview.gap*100)/100+' px gap':'');
 badge.style.cssText='position:fixed;left:'+Math.max(8,r.left+8)+'px;top:'+Math.max(42,r.top+42)+'px;padding:5px 8px;background:#332b17;color:#ffe39a;border:1px solid #9d792d;border-radius:4px;font:11px sans-serif;z-index:13;pointer-events:none';
 overlay.appendChild(badge);
 layoutPresetPreview.positions.forEach(p=>{
  const o=items.get(p.id);if(!o)return;
  const ghost=document.createElement('div');ghost.className='pf-layout-preset-object';
  ghost.style.cssText='position:fixed;left:'+(r.left+p.x*r.width/canvas.width)+'px;top:'+(r.top+p.y*r.height/canvas.height)+'px;width:'+(p.w*r.width/canvas.width)+'px;height:'+(p.h*r.height/canvas.height)+'px;border:2px dashed #7dd3fc;background:rgba(125,211,252,.12);box-sizing:border-box;pointer-events:none;z-index:11';
  overlay.appendChild(ghost);
 });
}
function applyLayoutPreset(){
 if(!layoutPresetPreview)return notify('Create a layout preset preview first');
 const p=layoutPresetPreview,selected=new Set(state.selected);
 if(p.ids.some(id=>!selected.has(id))||p.ids.some(id=>!state.items.some(o=>o.id===id&&!o.locked&&o.visible))){
  layoutPresetPreview=null;render();return notify('Selection changed; create a new preset preview');
 }
 snap();
 p.positions.forEach(pos=>{const o=state.items.find(item=>item.id===pos.id);if(o){o.x=pos.x;o.y=pos.y;o.w=pos.w;o.h=pos.h}});
 layoutPresetPreview=null;render();notify('Layout preset applied · one undo step created');
}
function cancelLayoutPreset(){
 if(!layoutPresetPreview)return;
 layoutPresetPreview=null;render();notify('Layout preset preview cancelled');
}
$('layerAlignLeft').onclick=()=>alignSelection('left');
$('layerAlignHCenter').onclick=()=>alignSelection('hcenter');
$('layerAlignRight').onclick=()=>alignSelection('right');
$('layerAlignTop').onclick=()=>alignSelection('top');
$('layerAlignVCenter').onclick=()=>alignSelection('vcenter');
$('layerAlignBottom').onclick=()=>alignSelection('bottom');
$('layerDistributeH').onclick=()=>previewDistribution('h');
$('layerDistributeV').onclick=()=>previewDistribution('v');
$('layerDistributionApply').onclick=applyDistributionPreview;
$('layerDistributionCancel').onclick=cancelDistributionPreview;
$('layerPresetApply').onclick=applyLayoutPreset;
$('layerPresetCancel').onclick=cancelLayoutPreset;
$('layerEqualWidth').onclick=()=>previewLayoutPreset('width');
$('layerEqualHeight').onclick=()=>previewLayoutPreset('height');
$('layerMatchSize').onclick=()=>previewLayoutPreset('size');
$('layerMarginsH').onclick=()=>previewLayoutPreset('margin-h');
$('layerMarginsV').onclick=()=>previewLayoutPreset('margin-v');
$('layerCanvasLeft').onclick=()=>previewLayoutPreset('canvas-left');
$('layerCanvasHCenter').onclick=()=>previewLayoutPreset('canvas-hcenter');
$('layerCanvasRight').onclick=()=>previewLayoutPreset('canvas-right');
$('layerCanvasTop').onclick=()=>previewLayoutPreset('canvas-top');
$('layerCanvasVCenter').onclick=()=>previewLayoutPreset('canvas-vcenter');
$('layerCanvasBottom').onclick=()=>previewLayoutPreset('canvas-bottom');
$('layerGroup').onclick=()=>{const ids=[...new Set(state.selected)].filter(id=>state.items.some(o=>o.id===id));if(ids.length<2)return notify('Shift-click at least two layers to group them');snap();const groupId='G'+Date.now().toString(36);ids.forEach(id=>{const o=state.items.find(x=>x.id===id);o.groupId=groupId;o.groupName='Group '+groupId.slice(-4)});render();notify(ids.length+' layers grouped')};
$('layerUngroup').onclick=()=>{const ids=state.selected.length?state.selected:[state.active];const groups=new Set(ids.map(id=>state.items.find(o=>o.id===id)?.groupId).filter(Boolean));if(!groups.size)return notify('Select a grouped layer first');snap();state.items.forEach(o=>{if(groups.has(o.groupId)){delete o.groupId;delete o.groupName}});render();notify('Layer group separated')};
$('layerRename').onclick=()=>{const o=active();if(!o)return notify('Select a layer first');const name=window.prompt('Layer name',o.name);if(name&&name.trim()){snap();o.name=name.trim().slice(0,80);render()}};
$('layerReplaceBackground').onclick=()=>$('layerBackgroundInput').click();
$('layerBackgroundInput').onchange=()=>{const file=$('layerBackgroundInput').files[0];if(!file)return;if(!file.type.startsWith('image/'))return notify('Choose a valid image file');const reader=new FileReader();reader.onload=()=>{const img=new Image();img.onload=()=>{if(!canvas.width||!canvas.height){canvas.width=img.width;canvas.height=img.height}const previous={data:nativeToDataURL('image/png'),width:canvas.width,height:canvas.height};backgroundUndo.push(previous);if(backgroundUndo.length>5)backgroundUndo.shift();const sx=img.width/canvas.width,sy=img.height/canvas.height;state.items.forEach(o=>{o.x*=sx;o.y*=sy;o.w*=sx;o.h*=sy;o.fontSize*=Math.min(sx,sy);if(Array.isArray(o.ocrBbox))o.ocrBbox=[o.ocrBbox[0]*sx,o.ocrBbox[1]*sy,o.ocrBbox[2]*sx,o.ocrBbox[3]*sy]});canvas.width=img.width;canvas.height=img.height;canvas.getContext('2d').drawImage(img,0,0);canvas.style.opacity='1';render();notify('Background replaced; editable layers scaled to the new image')};img.onerror=()=>notify('Could not load replacement background');img.src=reader.result};reader.readAsDataURL(file);$('layerBackgroundInput').value=''};
$('layerUndoBackground').onclick=()=>{if(!backgroundUndo.length)return notify('No background replacement to undo');const previous=backgroundUndo.pop(),img=new Image();img.onload=()=>{const sx=previous.width/canvas.width,sy=previous.height/canvas.height;state.items.forEach(o=>{o.x*=sx;o.y*=sy;o.w*=sx;o.h*=sy;o.fontSize*=Math.min(sx,sy);if(Array.isArray(o.ocrBbox))o.ocrBbox=[o.ocrBbox[0]*sx,o.ocrBbox[1]*sy,o.ocrBbox[2]*sx,o.ocrBbox[3]*sy]});canvas.width=previous.width;canvas.height=previous.height;canvas.getContext('2d').drawImage(img,0,0);canvas.style.opacity='1';render();notify('Previous background restored')};img.onerror=()=>notify('Could not restore previous background');img.src=previous.data};
$('layerText').onclick=()=>canvas.width&&add('text',{text:'Double-click to edit',color:$('color')?.value||'#202020'});
$('layerShape').onclick=()=>canvas.width&&add('shape',{w:180,h:90});
$('layerImage').onclick=()=>$('layerImageInput').click();
$('layerImageInput').onchange=()=>{const f=$('layerImageInput').files[0];if(!f)return;const rd=new FileReader();rd.onload=()=>{const im=new Image();im.onload=()=>{const o=add('image',{src:rd.result,w:Math.min(im.width,canvas.width*.4),h:Math.min(im.height,canvas.height*.4)});imageCache.set(o.id,im)};im.src=rd.result};rd.readAsDataURL(f)};
$('layerUp').onclick=()=>{const i=state.items.findIndex(o=>o.id===state.active);if(i>=0&&i<state.items.length-1){snap();[state.items[i],state.items[i+1]]=[state.items[i+1],state.items[i]];render()}};
$('layerDown').onclick=()=>{const i=state.items.findIndex(o=>o.id===state.active);if(i>0){snap();[state.items[i],state.items[i-1]]=[state.items[i-1],state.items[i]];render()}};
$('layerDuplicate').onclick=()=>{const o=active();if(o){snap();const cp={...o,id:'L'+(++state.seq),name:o.name+' copy',x:o.x+16,y:o.y+16};state.items.push(cp);state.active=cp.id;state.selected=[cp.id];render()}};
$('layerDelete').onclick=()=>{const o=active();if(o&&!o.locked){snap();state.items=state.items.filter(x=>x!==o);state.selected=state.selected.filter(id=>id!==o.id);state.active=state.items.at(-1)?.id||null;render()}};
$('layerUndo').onclick=()=>{if(!state.undo.length)return;state.redo.push(JSON.stringify(state.items));state.items=JSON.parse(state.undo.pop());state.active=state.items.at(-1)?.id||null;render()};
$('layerRedo').onclick=()=>{if(!state.redo.length)return;state.undo.push(JSON.stringify(state.items));state.items=JSON.parse(state.redo.pop());state.active=state.items.at(-1)?.id||null;render()};
function composite(){const out=document.createElement('canvas');out.width=canvas.width;out.height=canvas.height;const c=out.getContext('2d');c.drawImage(canvas,0,0);state.items.filter(o=>o.visible).forEach(o=>{if(o.type==='text'){c.fillStyle=o.background==='transparent'?'rgba(0,0,0,0)':o.background;if(o.background!=='transparent')c.fillRect(o.x,o.y,o.w,o.h);c.fillStyle=o.color;c.font=o.fontWeight+' '+o.fontSize+'px '+o.fontFamily;c.textBaseline='top';o.text.split('\n').forEach((line,i)=>c.fillText(line,o.x,o.y+i*o.fontSize*1.15))}else if(o.type==='table'){const colTotal=o.colWidths.reduce((a,v)=>a+(Number(v)||1),0),rowTotal=o.rowHeights.reduce((a,v)=>a+(Number(v)||1),0);c.font=o.fontSize+'px '+o.fontFamily;c.textBaseline='top';for(let row=0;row<o.rows;row++)for(let col=0;col<o.cols;col++){const index=row*o.cols+col,cover=(o.merges||[]).some(m=>{const dr=row-Math.floor(m.index/o.cols),dc=col-m.index%o.cols;return dr>=0&&dr<(m.rowSpan||1)&&dc>=0&&dc<(m.colSpan||1)&&(dr>0||dc>0)});if(cover)continue;const merge=(o.merges||[]).find(m=>m.index===index),cw=o.w*(Number(o.colWidths[col])||1)/colTotal,ch=o.h*(Number(o.rowHeights[row])||1)/rowTotal,x=o.x+o.w*o.colWidths.slice(0,col).reduce((a,v)=>a+(Number(v)||1),0)/colTotal,y=o.y+o.h*o.rowHeights.slice(0,row).reduce((a,v)=>a+(Number(v)||1),0)/rowTotal;const mergedWidth=merge?cw*(merge.colSpan||1):cw,mergedHeight=merge?ch*(merge.rowSpan||1):ch;c.fillStyle=row===0?o.headerBackground:o.background;c.fillRect(x,y,mergedWidth,mergedHeight);c.strokeStyle=o.gridColor;c.lineWidth=1;c.strokeRect(x,y,mergedWidth,mergedHeight);c.fillStyle=o.color;c.textAlign=o.alignment;c.textBaseline='top';const pad=4,maxWidth=Math.max(1,mergedWidth-pad*2),raw=String(o.cells[index]||''),lines=[];raw.split('\n').forEach(part=>{if(o.wrap===false){lines.push(part);return}let line='';part.split(/\\s+/).forEach(word=>{const test=line?line+' '+word:word;if(line&&c.measureText(test).width>maxWidth){lines.push(line);line=word}else line=test});lines.push(line)});const lineHeight=o.fontSize*1.2,totalHeight=lines.length*lineHeight,vertical=o.verticalAlign||'top';let textY=y+pad+(vertical==='middle'?Math.max(0,(mergedHeight-pad*2-totalHeight)/2):vertical==='bottom'?Math.max(0,mergedHeight-pad*2-totalHeight):0);lines.forEach(line=>{const textX=x+(o.alignment==='left'?pad:o.alignment==='center'?mergedWidth/2:mergedWidth-pad);c.fillText(line,textX,textY,maxWidth);textY+=lineHeight})}}else if(o.type==='shape'){c.fillStyle=o.fill+'22';c.strokeStyle=o.fill;c.lineWidth=2;c.fillRect(o.x,o.y,o.w,o.h);c.strokeRect(o.x,o.y,o.w,o.h)}else if(o.type==='image'){const im=imageCache.get(o.id);if(im&&im.complete)c.drawImage(im,o.x,o.y,o.w,o.h)}});return out}
function exportBlob(type,quality){return new Promise(resolve=>composite().toBlob(resolve,type,quality))}
const nativeToBlob=canvas.toBlob.bind(canvas),nativeToDataURL=canvas.toDataURL.bind(canvas);canvas.toBlob=(callback,type,quality)=>composite().toBlob(callback,type,quality);canvas.toDataURL=(type,quality)=>composite().toDataURL(type,quality);
async function cleanSelectedOCR(){const o=active();if(!o||!o.ocr||!Array.isArray(o.ocrBbox))return notify('Select an OCR text layer first');const [x,y,w,h]=o.ocrBbox.map(v=>Math.round(Number(v)));if(![x,y,w,h].every(Number.isFinite)||w<=0||h<=0||x<0||y<0||x+w>canvas.width||y+h>canvas.height)return notify('OCR bounding box is invalid');try{const source=await new Promise((resolve,reject)=>nativeToBlob(b=>b?resolve(b):reject(new Error('Could not read page image')),'image/png'));const backup=nativeToDataURL('image/png');const form=new FormData();form.append('file',source,'page.png');form.append('x',x);form.append('y',y);form.append('width',w);form.append('height',h);form.append('padding',Math.max(5,Math.round(h*.35)));form.append('radius',3.5);const response=await fetch('/api/inpaint',{method:'POST',body:form});if(!response.ok)throw new Error(await response.text());const blob=await response.blob(),url=URL.createObjectURL(blob),img=new Image();img.onload=()=>{state.cleanUndo.push(backup);canvas.width=img.width;canvas.height=img.height;canvas.getContext('2d').drawImage(img,0,0);URL.revokeObjectURL(url);o.background='transparent';render();notify('Original OCR text cleaned. Replacement remains editable.')};img.onerror=()=>{URL.revokeObjectURL(url);notify('Could not load reconstructed page')};img.src=url}catch(e){notify('Clean text failed: '+e.message)}}function undoClean(){if(!state.cleanUndo.length)return notify('No background-clean operation to undo');const img=new Image();img.onload=()=>{canvas.width=img.width;canvas.height=img.height;canvas.getContext('2d').drawImage(img,0,0);render();notify('Background restored')};img.src=state.cleanUndo.pop()}$('layerCleanText').onclick=cleanSelectedOCR;$('layerUndoClean').onclick=undoClean;$('layerExport').onclick=async()=>{if(!canvas.width)return notify('Open a document first');const blob=await exportBlob('image/png');const a=document.createElement('a'),u=URL.createObjectURL(blob);a.href=u;a.download='pixelforge-layers.png';a.click();URL.revokeObjectURL(u)};
function saveProject(){const project={format:'pixelforge-project',version:1,canvas:{width:canvas.width,height:canvas.height,data:nativeToDataURL('image/png')},layers:state.items,sequence:state.seq,collapsedGroups:state.collapsedGroups};const blob=new Blob([JSON.stringify(project)],{type:'application/json'});const a=document.createElement('a'),u=URL.createObjectURL(blob);a.href=u;a.download='pixelforge-project.pfx';a.click();URL.revokeObjectURL(u)}
$('layerSave').onclick=()=>{if(!canvas.width)return notify('Open a document first');saveProject()};
$('layerLoad').onclick=()=>$('layerProjectInput').click();
$('layerProjectInput').onchange=()=>{const f=$('layerProjectInput').files[0];if(!f)return;const rd=new FileReader();rd.onload=()=>{try{const p=JSON.parse(rd.result);if(p.format!=='pixelforge-project'||!p.canvas?.data||!Array.isArray(p.layers))throw Error('Invalid PixelForge project');const im=new Image();im.onload=()=>{canvas.width=im.width;canvas.height=im.height;canvas.getContext('2d').drawImage(im,0,0);state.items=p.layers;state.collapsedGroups=Array.isArray(p.collapsedGroups)?p.collapsedGroups:[];imageCache.clear();state.items.filter(o=>o.type==='image').forEach(o=>{const layerImage=new Image();layerImage.onload=()=>render();layerImage.src=o.src;imageCache.set(o.id,layerImage)});state.seq=p.sequence||p.layers.length;state.active=state.items.at(-1)?.id||null;state.selected=state.active?[state.active]:[];state.undo=[];state.redo=[];render();notify('Editable project opened')};im.src=p.canvas.data}catch(e){notify('Project could not be opened: '+e.message)}};rd.readAsText(f)};

window.PF_IMPORT_TABLES=(tables)=>{if(!Array.isArray(tables)||!canvas.width)return 0;let added=0;tables.forEach((table,index)=>{const key=JSON.stringify(table.bbox);if(state.items.some(item=>item.type==='table'&&item.detectedTableKey===key))return;const values=Array((table.rows||0)*(table.columns||0)).fill('');(table.cells||[]).forEach(cell=>{const at=cell.row*(table.columns||1)+cell.column;if(at>=0&&at<values.length)values[at]=cell.text||''});const [x,y,w,h]=table.bbox;const item=add('table',{name:'Detected table '+(index+1),x,y,w,h,rows:table.rows,cols:table.columns,cells:values,fontSize:16,color:'#202020',background:'#ffffff',headerBackground:'#e9e5f5',gridColor:'#777777',alignment:'left'});item.detectedTableKey=key;item.detected=true;added++});if(added){render();notify(added+' scanned table(s) converted to editable table layers.')}return added};
window.PF_IMPORT_OCR=(results)=>{if(!Array.isArray(results)||!canvas.width)return;const lines=results.filter(x=>x.type==='line');if(!lines.length)return;const existing=new Set(state.items.filter(x=>x.ocr).map(x=>x.ocrKey));let added=0;lines.forEach((line,i)=>{const key=JSON.stringify([line.bbox,line.text]);if(existing.has(key))return;const [x,y,w,h]=line.bbox;const style=line.style||{};const layout=line.layout||{};add('text',{name:(layout.role||'OCR line')+' '+(i+1),text:line.text,x,y,w:Math.max(w,24),h:Math.max(h,18),fontSize:Math.max(9,Number(style.font_size)||Math.round(h*.82)),color:style.text_color||'#202020',background:style.background_color||'transparent',fontFamily:'Arial,sans-serif',fontWeight:layout.role==='title'||layout.role==='heading'?'bold':'normal',alignment:style.alignment||'left',ocr:true,ocrKey:key,ocrRole:layout.role||'body'});const item=state.items.at(-1);item.ocrKey=key;item.ocrBbox=[...line.bbox];item.background='transparent';existing.add(key);added++});if(added){render();notify(added+' OCR text layers created. Select one and use Clean OCR text to reconstruct its background.')}}
const enhancementUndo=[];
window.PF_BASE_TO_BLOB=(type='image/png')=>new Promise((resolve,reject)=>nativeToBlob(b=>b?resolve(b):reject(new Error('Could not capture base image')),type));
window.PF_REPLACE_BASE_IMAGE=blob=>new Promise((resolve,reject)=>{const url=URL.createObjectURL(blob),img=new Image();img.onload=()=>{enhancementUndo.push({data:nativeToDataURL('image/png'),width:canvas.width,height:canvas.height});const sx=img.width/canvas.width,sy=img.height/canvas.height;state.items.forEach(o=>{o.x*=sx;o.y*=sy;o.w*=sx;o.h*=sy;o.fontSize*=Math.min(sx,sy);if(Array.isArray(o.ocrBbox))o.ocrBbox=[o.ocrBbox[0]*sx,o.ocrBbox[1]*sy,o.ocrBbox[2]*sx,o.ocrBbox[3]*sy]});canvas.width=img.width;canvas.height=img.height;canvas.getContext('2d').drawImage(img,0,0);URL.revokeObjectURL(url);render();resolve()};img.onerror=()=>{URL.revokeObjectURL(url);reject(new Error('Could not load restored image'))};img.src=url});
window.PF_CLEAR_ENHANCEMENT_UNDO=()=>{enhancementUndo.length=0};
window.PF_UNDO_ENHANCEMENT=()=>new Promise((resolve,reject)=>{if(!enhancementUndo.length)return reject(new Error('No enhancement to undo'));const previous=enhancementUndo.pop(),img=new Image();img.onload=()=>{const sx=previous.width/canvas.width,sy=previous.height/canvas.height;state.items.forEach(o=>{o.x*=sx;o.y*=sy;o.w*=sx;o.h*=sy;o.fontSize*=Math.min(sx,sy);if(Array.isArray(o.ocrBbox))o.ocrBbox=[o.ocrBbox[0]*sx,o.ocrBbox[1]*sy,o.ocrBbox[2]*sx,o.ocrBbox[3]*sy]});canvas.width=previous.width;canvas.height=previous.height;canvas.getContext('2d').drawImage(img,0,0);render();resolve()};img.onerror=()=>reject(new Error('Could not restore original image'));img.src=previous.data});
window.PF_GET_PROJECT=()=>({format:'pixelforge-project',version:1,layers:state.items,active:state.active});
window.PF_LOAD_PROJECT_LAYERS=(items,activeId=null)=>{
 if(!Array.isArray(items))return false;
 state.items=JSON.parse(JSON.stringify(items));
 state.seq=Math.max(state.seq,...state.items.map(item=>Number(String(item.id||'').replace(/^L/,''))||0));
 state.active=state.items.some(item=>item.id===activeId)?activeId:(state.items.at(-1)?.id||null);
 imageCache.clear();
 state.items.filter(item=>item.type==='image').forEach(item=>{const image=new Image();image.onload=()=>{if(canvas.width)render()};image.src=item.src;imageCache.set(item.id,image)});
 if(canvas.width)render();
 return true;
};
window.PF_PROJECT_STATE_CHANGED=null;
canvas.addEventListener('pointerdown',event=>{
 if(event.target!==canvas||!canvas.width||!canvas.height)return;
 event.preventDefault();
 const startX=event.clientX,startY=event.clientY,r=rect();
 const box=document.createElement('div');box.className='pf-marquee';
 box.style.cssText='position:fixed;border:1px solid #69c9ff;background:rgba(65,170,255,.12);pointer-events:none;z-index:8;box-sizing:border-box';
 overlay.appendChild(box);
 let moved=false;
 const update=v=>{
  const left=Math.min(startX,v.clientX),top=Math.min(startY,v.clientY),width=Math.abs(v.clientX-startX),height=Math.abs(v.clientY-startY);
  if(width>3||height>3)moved=true;
  box.style.left=left+'px';box.style.top=top+'px';box.style.width=width+'px';box.style.height=height+'px';
 };
 const finish=v=>{
  window.removeEventListener('pointermove',update);
  window.removeEventListener('pointerup',finish);
  box.remove();
  if(!moved){
   if(!event.shiftKey&&!event.ctrlKey&&!event.metaKey){state.selected=[];state.active=null;render()}
   return;
  }
  update(v);
  const left=(Math.min(startX,v.clientX)-r.left)*canvas.width/r.width;
  const right=(Math.max(startX,v.clientX)-r.left)*canvas.width/r.width;
  const top=(Math.min(startY,v.clientY)-r.top)*canvas.height/r.height;
  const bottom=(Math.max(startY,v.clientY)-r.top)*canvas.height/r.height;
  const hits=state.items.filter(o=>o.visible&&o.x<right&&o.x+o.w>left&&o.y<bottom&&o.y+o.h>top).map(o=>o.id);
  state.selected=(event.shiftKey||event.ctrlKey||event.metaKey)?[...new Set([...state.selected,...hits])]:hits;
  state.active=state.selected.at(-1)||null;
  render();
 };
 window.addEventListener('pointermove',update);
 window.addEventListener('pointerup',finish,{once:true});
});
const redraw=()=>{if(canvas.width)render()};new ResizeObserver(redraw).observe(canvas);window.addEventListener('resize',redraw);window.addEventListener('scroll',redraw,true);
const mo=new MutationObserver(()=>{if(!canvas.width){state.items=[];state.active=null;state.undo=[];state.redo=[];render()}else{detectResponsiveCanvasResize();render()}});mo.observe(canvas,{attributes:true,attributeFilter:['width','height','hidden']});
document.addEventListener('keydown',e=>{
 const target=document.activeElement,typing=['INPUT','TEXTAREA','SELECT'].includes(target?.tagName)||target?.isContentEditable;
 if(typing)return;
 if((e.key==='Delete'||e.key==='Backspace')&&state.selected.length){
  const ids=new Set(state.selected),removable=state.items.filter(o=>ids.has(o.id)&&!o.locked);
  if(!removable.length)return;
  e.preventDefault();snap();state.items=state.items.filter(o=>!ids.has(o.id)||o.locked);
  state.selected=state.selected.filter(id=>state.items.some(o=>o.id===id));state.active=state.selected.at(-1)||state.items.at(-1)?.id||null;render();return;
 }
 const delta=e.shiftKey?10:1,dx=e.key==='ArrowLeft'?-delta:e.key==='ArrowRight'?delta:0,dy=e.key==='ArrowUp'?-delta:e.key==='ArrowDown'?delta:0;
 if((dx||dy)&&state.selected.length){
  const movable=state.items.filter(o=>state.selected.includes(o.id)&&!o.locked&&o.visible);if(!movable.length)return;
  e.preventDefault();snap();movable.forEach(o=>{o.x=Math.max(0,Math.min(canvas.width-o.w,o.x+dx));o.y=Math.max(0,Math.min(canvas.height-o.h,o.y+dy))});render();
 }
});

window.PF_AI_EXEC=(intent)=>{
 const o=state.items.find(item=>item.id===intent.layerId)||state.items.find(item=>intent.target&&((item.text||'').toLowerCase().includes(String(intent.target).toLowerCase())||item.name.toLowerCase().includes(String(intent.target).toLowerCase())))||active();
 const action=intent.action;
 if(action==='undo'){if(!state.undo.length)return {ok:false,message:'There is no layer edit to undo.'};state.redo.push(JSON.stringify(state.items));state.items=JSON.parse(state.undo.pop());state.active=state.items.at(-1)?.id||null;render();return {ok:true,message:'Last layer edit undone.'}}
 if(action==='redo'){if(!state.redo.length)return {ok:false,message:'There is no layer edit to redo.'};state.undo.push(JSON.stringify(state.items));state.items=JSON.parse(state.redo.pop());state.active=state.items.at(-1)?.id||null;render();return {ok:true,message:'Layer edit restored.'}}
 if(action==='add_text'){if(!canvas.width)return {ok:false,message:'Open a document first.'};const item=add('text',{name:'AI text',text:intent.text||'New text',x:40,y:40,w:Math.min(360,canvas.width-50),h:Math.max(44,Number(intent.fontSize)||28)*2,fontSize:Number(intent.fontSize)||28,color:intent.color||'#202020',background:'transparent'});return {ok:true,message:'Editable text layer added. Drag it into position.' ,layerId:item.id}}
 if(!o)return {ok:false,message:'No matching editable layer found. Run Analyze Layout or select a layer first.'};
 if(o.locked)return {ok:false,message:'The selected layer is locked. Unlock it in Layers first.'};
 if(!['text','table'].includes(o.type)&&!['delete','move'].includes(action))return {ok:false,message:'This command currently supports text and table layers.'};
 snap();
 if(action==='replace_text'&&o.type==='text'){o.text=String(intent.text||'');o.h=Math.max(o.h,o.fontSize*1.5);state.active=o.id}
 else if(action==='set_font_size'){o.fontSize=Math.max(6,Math.min(240,Number(intent.fontSize)||o.fontSize));}
 else if(action==='set_color'){o.color=intent.color}
 else if(action==='set_alignment'){o.alignment=intent.alignment}
 else if(action==='move'){o.x=Math.max(0,Math.min(canvas.width-o.w,o.x+(Number(intent.dx)||0)));o.y=Math.max(0,Math.min(canvas.height-o.h,o.y+(Number(intent.dy)||0)))}
 else if(action==='delete'){state.items=state.items.filter(item=>item!==o);state.active=state.items.at(-1)?.id||null}
 else if(action==='add_table_column'&&o.type==='table'){for(let row=o.rows-1;row>=0;row--)o.cells.splice((row+1)*o.cols,'0','');o.colWidths.push(1);o.cols++;o.merges=[]}
 else if(action==='add_table_row'&&o.type==='table'){o.cells.push(...Array(o.cols).fill(''));o.rowHeights.push(1);o.rows++;o.merges=[]}
 else if(action==='set_cell'&&o.type==='table'){const row=Math.max(1,Math.min(o.rows,Number(intent.row)||1))-1,col=Math.max(1,Math.min(o.cols,Number(intent.column)||1))-1;o.cells[row*o.cols+col]=String(intent.text||'')}
 else {state.undo.pop();return {ok:false,message:'That edit is not supported for this layer type.'}}
 render();return {ok:true,message:'Applied to '+o.name+'.',layerId:o.id}
};
window.PF_AI_LAYERS=()=>state.items.map(o=>({id:o.id,type:o.type,name:o.name,text:o.text||'',locked:o.locked,visible:o.visible,groupId:o.groupId||null,active:o.id===state.active,selected:state.selected.includes(o.id)}));
window.PF_LAYER_GROUPS=()=>[...new Set(state.items.map(o=>o.groupId).filter(Boolean))].map(id=>({id,name:state.items.find(o=>o.groupId===id)?.groupName||id,layers:state.items.filter(o=>o.groupId===id).map(o=>o.id)}));

})();
