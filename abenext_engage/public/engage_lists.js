(() => {
"use strict";
const make=(tag,cls,text)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(text!==undefined)n.textContent=text;return n;};
const paths={view:"M2 12c5-9 15-9 20 0-5 9-15 9-20 0Z M15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0",edit:"M4 20l4-1 12-12-4-4L4 15z M14 5l4 4",delete:"M3 6h18 M9 6V3h6v3 M5 6l1 14h12l1-14 M10 10v6 M14 10v6",generic:"M5 4h14v16H5z M8 8h8 M8 12h8 M8 16h5"};
function icon(kind){const svg=document.createElementNS("http://www.w3.org/2000/svg","svg"),p=document.createElementNS(svg.namespaceURI,"path");svg.setAttribute("viewBox","0 0 24 24");svg.setAttribute("aria-hidden","true");svg.setAttribute("fill","none");svg.setAttribute("stroke","currentColor");svg.setAttribute("stroke-width","1.7");svg.setAttribute("stroke-linecap","round");svg.setAttribute("stroke-linejoin","round");p.setAttribute("d",paths[kind]);svg.append(p);return svg;}
// Use one floating action menu for all record tables. A body-level menu
// avoids clipping by the horizontally scrollable table wrapper.
let active=null, popup=null;
function closeRowMenu(restore=false){
 const prior=active;active=null;
 if(prior)prior.trigger.setAttribute("aria-expanded","false");
 if(popup){popup.remove();popup=null;}
 if(restore&&prior?.trigger.isConnected)prior.trigger.focus();
}
function actionKind(text){return /^(edit|rename)$/i.test(text)?"edit":/^(view|open|preview|details)$/i.test(text)?"view":/^(delete|remove)$/i.test(text)?"delete":"generic";}
function controlsIn(cell){
 return Array.from(cell.querySelectorAll("button,a[href]")).filter(b=>!b.matches(".engage-row-menu-trigger,.engage-row-main")&&!b.closest("[hidden]")&&(b.getAttribute("aria-label")||b.title||b.textContent.trim()));
}
function controlLabel(b){return b.getAttribute("aria-label")||b.title||b.textContent.trim();}
function disabledControl(b){return !!b.disabled||b.getAttribute("aria-disabled")==="true";}
function viewSummary(row,labels,action){
 const dialog=make("dialog","engage-record-view");dialog.setAttribute("aria-label","Record details");
 const heading=make("h3",null,"Record details"),list=make("dl");
 labels.forEach((label,i)=>{
  if(i===action||row.cells[i+1]?.hidden)return;
  list.append(make("dt",null,label),make("dd",null,row.cells[i+1]?.textContent.trim()||"—"));
 });
 const help=make("p","studio-help","Read-only details from the loaded list.");
 const close=make("button","studio-reset","Close");close.type="button";close.addEventListener("click",()=>dialog.close());
 dialog.append(heading,list,help,close);document.body.append(dialog);
 dialog.addEventListener("close",()=>dialog.remove(),{once:true});dialog.showModal();close.focus();
}
function rowEntries(row,cell,labels,action){
 const originals=controlsIn(cell);
 const entries=originals.map(control=>({text:controlLabel(control),disabled:disabledControl(control),
  run:()=>{if(row.isConnected&&control.isConnected&&!disabledControl(control))control.click();}}));
 if(!entries.some(e=>/^(view|open|details)$/i.test(e.text)))entries.unshift({text:"View",disabled:false,run:()=>{if(row.isConnected)viewSummary(row,labels,action);}});
 return entries;
}
function openRowMenu(trigger,row,cell,labels,action){
 if(active?.trigger===trigger){closeRowMenu(true);return;}
 closeRowMenu();
 const entries=rowEntries(row,cell,labels,action);
 popup=make("div","engage-row-menu");popup.setAttribute("role","group");popup.setAttribute("aria-label","Record actions");
 for(const entry of entries){
  const b=make("button","engage-row-menu-item");b.type="button";b.disabled=entry.disabled;
  const kind=actionKind(entry.text);b.dataset.actionKind=kind;
  b.append(icon(kind),make("span",null,entry.text));
  b.addEventListener("click",()=>{closeRowMenu(true);entry.run();});popup.append(b);
 }
 document.body.append(popup);active={trigger,row,cell};
 trigger.setAttribute("aria-expanded","true");
 const rect=trigger.getBoundingClientRect(),menu=popup.getBoundingClientRect();
 const left=Math.max(8,Math.min(rect.right-menu.width,window.innerWidth-menu.width-8));
 const below=rect.bottom+5,above=rect.top-menu.height-5;
 popup.style.left=left+"px";popup.style.top=Math.max(8,below+menu.height<=window.innerHeight-8?below:above)+"px";
 (popup.querySelector("button:not(:disabled)")||trigger).focus();
}
document.addEventListener("click",e=>{if(active&&!active.trigger.contains(e.target)&&!popup?.contains(e.target))closeRowMenu();});
document.addEventListener("keydown",e=>{
 if(!active)return;
 if(e.key==="Escape"){e.preventDefault();closeRowMenu(true);return;}
 if(!popup?.contains(document.activeElement))return;
 if(e.key==="Tab"){closeRowMenu(true);return;}
 const buttons=Array.from(popup.querySelectorAll("button:not(:disabled)"));if(!buttons.length)return;
 if(["ArrowDown","ArrowUp","Home","End"].includes(e.key)){
  e.preventDefault();const i=buttons.indexOf(document.activeElement);
  buttons[e.key==="Home"?0:e.key==="End"?buttons.length-1:(i+(e.key==="ArrowDown"?1:-1)+buttons.length)%buttons.length].focus();
 }
});
window.addEventListener("resize",()=>closeRowMenu());
document.addEventListener("scroll",e=>{if(active&&!popup?.contains(e.target))closeRowMenu();},true);
// ---- How a value reads on screen. The records and the server values do not change.
const MONTHS=["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
const WORDS={"completed":"Completed","no-answer":"No answer","busy":"Busy","failed":"Failed","canceled":"Cancelled","outgoing":"Outgoing","incoming":"Incoming","terminal":"Finished","submitted":"In progress","reserved":"Preparing","uncertain":"Not confirmed","Unknown":"—"};
const TONES=[["success",/^(on|active|ready|completed|saved|reviewed|reached|connected|yes)$/i],["warning",/^(pending|due|retry scheduled|awaiting outcome|busy|no answer|not answered|paused|not confirmed|in progress)$/i],["error",/^(blocked|failed|no|unavailable)$/i],["info",/^(scheduled|incoming|outgoing|preparing)$/i]];
const tone=text=>(TONES.find(([,test])=>test.test(text))||["neutral"])[0];
const inline=text=>text.replace(/\b(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{2}:\d{2}))?(?![\d:-])/g,(_,y,m,d,t)=>MONTHS[m-1]?Number(d)+" "+MONTHS[m-1]+" "+y+(t?", "+t:""):_);
function readable(text){
 const d=/^(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{2}:\d{2})(?::\d{2}(?:\.\d+)?)?)?$/.exec(text);
 if(d)return Number(d[3])+" "+MONTHS[Number(d[2])-1]+" "+d[1]+(d[4]?", "+d[4]:"");
 const t=/^(\d{2}:\d{2}):00$/.exec(text);
 return t?t[1]:Object.hasOwn(WORDS,text)?WORDS[text]:inline(text);
}
const PILL=/^(status|state|direction|result|calls)$/i,CHIP=/^(language|ai provider|voice provider|provider|type|ai agent|voice|match|source|action|kind)$/i,TITLED=/^(agent name|contact name|connection name|channel|contact)$/i,TIGHT=/^(status|state|direction|result|language|type|due date|due time|timezone|call time|next call|utc|created|mobile number|reference|duration|attempts|retries)$/i;
function dress(row,labels,action){
 labels.forEach((label,i)=>{
  const cell=row.cells[i+1];if(!cell||i===action||cell.dataset.label)return;
  const node=cell.firstChild,raw=cell.textContent.trim();
  cell.dataset.label=label;cell.dataset.sort=raw;
  if(TIGHT.test(label))cell.classList.add("engage-tight");
  if(node?.nodeType===3){
   const plain=node.nodeValue.trim(),text=table_words(row,label,readable(plain));
   if(text!==node.nodeValue)node.nodeValue=text;
   if(PILL.test(label)&&text&&text!=="—"){const pill=make("span","engage-pill",text);pill.dataset.tone=tone(text);node.replaceWith(pill);}
   else if(CHIP.test(label)&&i>0&&text&&text!=="—")node.replaceWith(make("span","engage-chip",text));
  }
  for(const extra of cell.children)if(!extra.children.length&&!extra.matches("button,a,.engage-pill")){const text=inline(extra.textContent);if(text!==extra.textContent)extra.textContent=text;}
  if(i===0){cell.classList.add("engage-title-cell");if(TITLED.test(label))cell.dataset.initials=raw.split(/\s+/).slice(0,2).map(w=>[...w][0]||"").join("").toUpperCase();}
 });
}
// A status can have an explanation under it; filters use the status alone.
const statusOf=cell=>(cell.querySelector(".engage-pill")||cell).textContent.trim();
// A stored connection is a finished record for the owner, not a draft.
function table_words(row,label,text){return text==="Draft"&&row.parentElement?.id==="provider-list-body"&&/^status$/i.test(label)?"Saved":text;}
function enhance(table){
 const body=table.tBodies[0],header=table.tHead?.rows[0];if(!body||!header||!body.id||table.dataset.connectList)return;
 table.dataset.connectList="1";
 const cols=Array.from(header.cells),labels=cols.map(c=>c.textContent.trim()),n=cols.length;
 const action=/^Actions?$/i.test(labels[n-1])?n-1:-1;
 if(action>=0){labels[action]="Actions";cols[action].textContent="Actions";cols[action].classList.add("engage-actions-heading");}
 const specialized=body.id==="live-history-rows";const originalSearch=document.getElementById(({ "provider-list-body":"provider-list-search","e2-list":"e2-search","e3-rows":"e3-search","e4-rows":"e4-search","e5-rows":"e5-search" })[body.id]||"");const originalState=body.id==="e3-rows"?document.getElementById("e3-state-filter"):null;const state=specialized||originalState?-1:labels.findIndex(s=>/^(status|state)$/i.test(s));
 const toolbar=make("div","engage-local-list-tools"),filter=make("select"),search=make("input"),count=make("span","studio-help"),settings=make("details","engage-list-settings"),choices=make("div","engage-list-options"),summary=make("summary",null,"Columns"),clear=make("button","studio-reset","Clear"),selectedOnly=make("input");
 clear.type="button";filter.setAttribute("aria-label","Filter loaded records by status");search.type="search";search.placeholder="Search";search.setAttribute("aria-label","Filter loaded rows");selectedOnly.type="checkbox";count.setAttribute("aria-live","polite");
 const label=make("label","engage-selected-filter");label.append(selectedOnly,document.createTextNode("Selected only"));
 settings.append(summary,choices);
 const actions=make("details","engage-list-actions"),actionSummary=make("summary",null,"Actions"),actionItems=make("div","engage-list-action-menu");
 actions.append(actionSummary,actionItems);
 const checks=cols.map((c,i)=>{const check=make("input");check.type="checkbox";check.checked=!c.hasAttribute("data-off");check.disabled=i===0||i===action;const l=make("label");l.append(check,document.createTextNode(labels[i]));choices.append(l);check.addEventListener("change",render);return check;});
 // Move existing controls, not copies, so every original event handler and
 // server-side filter continues to work. Do not move setup or editor fields.
 const filterIds=({
  "live-history-rows":["live-history-search","live-history-direction","live-history-carrier"],
  "e3-rows":["e3-queue-rule","e3-state-filter"],
  "e4-rows":["e4-type-filter"]
 })[body.id]||[];
 const moved=[];
 function attachControl(control){
  if(!control||moved.includes(control))return;
  const wrapper=control.closest(".studio-field"),parent=wrapper?.parentElement;
  const originalLabel=wrapper?.querySelector("label");
  if(originalLabel&&!control.getAttribute("aria-label"))control.setAttribute("aria-label",originalLabel.textContent.trim());
  if(control.tagName==="SELECT"&&originalLabel)control.title=originalLabel.textContent.trim();
  toolbar.append(control);moved.push(control);
  if(wrapper&&!wrapper.querySelector("input,select,button,textarea"))wrapper.hidden=true;
  if(parent?.matches(".directory-filter,.engage-list-toolbar")&&!parent.querySelector(".studio-field:not([hidden])")&&!Array.from(parent.children).some(el=>!el.hidden&&!el.matches(".studio-field")))parent.hidden=true;
 }
 if(originalSearch)attachControl(originalSearch);else if(!specialized&&!filterIds.includes("live-history-search"))toolbar.append(search);
 for(const id of filterIds)attachControl(document.getElementById(id));
 if(body.id==="e3-rows"&&document.getElementById("e3-queue-rule"))toolbar.append(document.getElementById("e3-refresh"));
 if(specialized){const reset=document.getElementById("live-history-reset");if(reset){reset.hidden=true;const old=reset.parentElement;if(old?.matches(".engage-list-toolbar")&&!old.querySelector(".studio-field:not([hidden])"))old.hidden=true;}}
 if(state>=0)toolbar.append(filter);toolbar.append(label,clear,settings,actions,count);
 table.parentElement.before(toolbar);
 // The count is in the toolbar; keep the page's own line for loading and problems only.
 const note=table.closest("section")?.querySelector(".provider-list-toolbar p[role=status]");
 if(note){const quiet=()=>note.classList.toggle("engage-count-line",/^(\d+ of \d+ [a-z- ]+|\d+ callbacks)$/i.test(note.textContent.trim()));new MutationObserver(quiet).observe(note,{childList:true,characterData:true,subtree:true});quiet();}
 const selection=make("th"),all=make("input");all.type="checkbox";all.setAttribute("aria-label","Select all visible loaded rows");selection.append(all);header.prepend(selection);
 const rowSelection=new WeakMap();
 function selectedRows(){return records().filter(row=>rowSelection.get(row)?.checked);}
 function menuButton(text,fn,disabled=false){const b=make("button",null,text);b.type="button";b.disabled=disabled;b.addEventListener("click",()=>{actions.open=false;fn();});actionItems.append(b);return b;}
 function exportRows(){
  const rows=selectedRows();if(!rows.length)return;
  const indices=cols.map((_,i)=>i).filter(i=>i!==action&&checks[i].checked);
  const csvCell=value=>{let s=String(value??"");if(/^[\s\uFEFF]*[=+@-]|^[\t\r\n]/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"';};
  const csv=[indices.map(i=>csvCell(labels[i])).join(","),...rows.map(row=>indices.map(i=>csvCell(row.cells[i+1].textContent.trim())).join(","))].join("\r\n");
  const url=URL.createObjectURL(new Blob([csv],{type:"text/csv;charset=utf-8"})),link=make("a");link.href=url;link.download="engage-"+body.id+".csv";document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
 }
 function renderActions(){
  const rows=selectedRows();actionSummary.textContent=rows.length?"Actions ("+rows.length+")":"Actions";actionItems.replaceChildren();
  menuButton("Select all visible",()=>{for(const r of records())if(!r.hidden)rowSelection.get(r).checked=true;render();},!records().some(r=>!r.hidden));
  menuButton("Clear selection",()=>{for(const r of records())rowSelection.get(r).checked=false;selectedOnly.checked=false;render();},!rows.length);
  menuButton("Export selected (CSV)",exportRows,!rows.length);
  // Only rows that can be seen: a ticked row behind a filter is not deleted.
  const going=action<0?[]:rows.filter(r=>!r.hidden).flatMap(r=>{const b=Array.from(r.cells[action+1].querySelectorAll("button")).find(x=>x.engageRemoval&&!x.disabled);return b?[{removal:b.engageRemoval,title:r.cells[1].textContent.trim().slice(0,60)}]:[];});
  if(going.length)menuButton("Delete selected ("+going.length+")",()=>window.EngageNotice.deleteMany(going,(i,n)=>{actionSummary.textContent="Deleting "+i+" of "+n+"…";})).dataset.actionKind="delete";
  if(action>=0){
   actionItems.append(make("div","engage-list-action-hint",rows.length===1?"Record actions":"Select one record for record actions."));
   if(rows.length===1){
    const row=rows[0],cell=row.cells[action+1];
    for(const entry of rowEntries(row,cell,labels,action)){
     menuButton(entry.text,()=>{if(row.isConnected&&rowSelection.get(row)?.checked&&!entry.disabled)entry.run();},entry.disabled);
    }
   }
  }
 }
 const sort={column:-1,dir:1};
 cols.forEach((c,i)=>{
  if(i===action)return;
  c.classList.add("engage-sortable");c.tabIndex=0;c.setAttribute("aria-sort","none");
  const go=()=>{sort.dir=sort.column===i?-sort.dir:1;sort.column=i;cols.forEach((x,k)=>{if(k!==action)x.setAttribute("aria-sort",k===i?(sort.dir>0?"ascending":"descending"):"none");});render();};
  c.addEventListener("click",go);c.addEventListener("keydown",e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();go();}});
 });
 function arrange(rows){
  if(sort.column<0)return;
  const key=r=>r.cells[sort.column+1].dataset.sort||"";
  const wanted=[...rows].sort((a,b)=>sort.dir*key(a).localeCompare(key(b),undefined,{numeric:true,sensitivity:"base"}));
  if(wanted.some((r,i)=>r!==rows[i]))body.append(...wanted);
 }
 function records(){return Array.from(body.rows).filter(row=>row.cells.length===n||(rowSelection.has(row)&&row.cells.length===n+1));}
 function decorate(row){
  if(!rowSelection.has(row)){
   const td=make("td","engage-select-cell"),check=make("input");check.type="checkbox";check.setAttribute("aria-label","Select row: "+row.cells[0].textContent.trim().slice(0,100));td.append(check);row.prepend(td);rowSelection.set(row,check);check.addEventListener("change",render);
  }
  if(action>=0){
   const cell=row.cells[action+1];cell.classList.add("engage-action-cell");
   for(const node of [...cell.childNodes])if(node.nodeType===3&&node.nodeValue.trim()==="—")node.remove();
   for(const b of controlsIn(cell))b.classList.add("engage-original-row-action");
   if(!cell.querySelector(".engage-row-menu-trigger")){
    // The usual next step has its own button; everything else stays in the menu.
    const main=()=>controlsIn(cell).find(b=>/^(edit|open|view)$/i.test(controlLabel(b))&&!b.classList.contains("engage-row-main"));
    if(main()){
     const quick=make("button","engage-row-main");quick.type="button";const text=controlLabel(main());
     quick.title=text;quick.setAttribute("aria-label",text+": "+row.cells[1].textContent.trim().slice(0,100));quick.append(icon(actionKind(text)));
     quick.addEventListener("click",()=>{const b=main();if(b&&!disabledControl(b))b.click();});cell.append(quick);
     row.classList.add("engage-row-link");
     row.addEventListener("click",e=>{if(e.target.closest("button,a,input,label,select,textarea")||String(getSelection()))return;const b=main();if(b&&!disabledControl(b))b.click();});
    }
    const trigger=make("button","engage-row-menu-trigger","⋮");trigger.type="button";
    trigger.setAttribute("aria-label","Actions for "+row.cells[1].textContent.trim().slice(0,100));
    trigger.setAttribute("aria-expanded","false");trigger.title="Actions";
    trigger.addEventListener("click",()=>openRowMenu(trigger,row,cell,labels,action));cell.append(trigger);
   }
  }
 }
 function render(){
  const rows=records();for(const row of rows){decorate(row);dress(row,labels,action);}
  arrange(rows);
  if(active&&(!active.trigger.isConnected||!active.row.isConnected))closeRowMenu();
  if(state>=0){
   const value=filter.value,values=[...new Set(rows.map(r=>statusOf(r.cells[state+1])).filter(Boolean))].sort();
   const current=Array.from(filter.options).map(o=>o.value);
   if(JSON.stringify(current)!==JSON.stringify(["",...values])){
    filter.replaceChildren(new Option("All statuses",""),...values.map(v=>new Option(v,v)));filter.value=values.includes(value)?value:"";
   }
  }
  const q=search.value.trim().toLowerCase();let visible=0,chosen=0,visibleChosen=0;
  cols.forEach((c,i)=>{c.hidden=!checks[i].checked;});
  for(const r of rows){
   const check=rowSelection.get(r);if(check.checked)chosen++;
   const text=Array.from(r.cells).slice(1).map(c=>c.textContent).join(" ").toLowerCase();
   r.hidden=Boolean((q&&!text.includes(q))||(state>=0&&filter.value&&statusOf(r.cells[state+1])!==filter.value)||(selectedOnly.checked&&!check.checked));
   for(let i=0;i<n;i++)r.cells[i+1].hidden=!checks[i].checked;
   if(!r.hidden){visible++;if(check.checked)visibleChosen++;}
  }
  for(const row of body.rows){if(!rowSelection.has(row)&&row.cells.length===1&&row.cells[0].colSpan>1){row.classList.add("engage-empty-row");row.cells[0].colSpan=1+checks.filter(c=>c.checked).length;}}
  count.textContent=(visible===rows.length?rows.length+(rows.length===1?" record":" records"):visible+" of "+rows.length)+(chosen?" · "+chosen+" selected":"");
  // Tools appear when they can do something.
  label.hidden=!chosen&&!selectedOnly.checked;actions.hidden=!chosen;if(!chosen)actions.open=false;
  clear.hidden=!(chosen||selectedOnly.checked||filter.value||search.value||originalSearch?.value||moved.some(el=>el!==originalSearch&&el.id!=="e3-queue-rule"&&el.value));
  toolbar.hidden=!rows.length&&clear.hidden&&!moved.some(el=>el.tagName==="SELECT");
  all.checked=visible>0&&visibleChosen===visible;all.indeterminate=visibleChosen>0&&visibleChosen<visible;all.disabled=!visible;
  if(active&&active.row.hidden)closeRowMenu();
  renderActions();
 }
 document.addEventListener("click",e=>{if(actions.open&&!actions.contains(e.target))actions.open=false;});
 actions.addEventListener("keydown",e=>{if(e.key==="Escape"){actions.open=false;actionSummary.focus();}});
 all.addEventListener("change",()=>{for(const r of records())if(!r.hidden)rowSelection.get(r).checked=all.checked;render();});
 for(const el of [search,filter,selectedOnly])el.addEventListener(el===search?"input":"change",render);
 clear.addEventListener("click",()=>{search.value="";filter.value="";if(originalSearch&&originalSearch.value){originalSearch.value="";originalSearch.dispatchEvent(new Event("input",{bubbles:true}));}for(const el of moved){if(el===originalSearch||el.id==="e3-queue-rule")continue;if(el.value){el.value="";el.dispatchEvent(new Event(el.tagName==="SELECT"?"change":"input",{bubbles:true}));}}selectedOnly.checked=false;for(const r of records()){const check=rowSelection.get(r);if(check)check.checked=false;}render();});
 // Render after existing app replaces rows. Observe child changes only;
 // don't alter application permissions, handlers or backend state.
 let queued=false;
 const observer=new MutationObserver(()=>{if(!queued){queued=true;queueMicrotask(()=>{queued=false;render();});}});
 observer.observe(body,{childList:true,subtree:true,attributes:true,attributeFilter:["disabled"]});
 render();
}
function init(){for(const table of document.querySelectorAll(".provider-table"))enhance(table);}
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init,{once:true});else init();
})();
