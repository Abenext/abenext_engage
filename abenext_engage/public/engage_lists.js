(() => {
"use strict";
const make=(tag,cls,text)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(text!==undefined)n.textContent=text;return n;};
const paths={view:"M2 12c5-9 15-9 20 0-5 9-15 9-20 0Z M15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0",edit:"M4 20l4-1 12-12-4-4L4 15z M14 5l4 4",delete:"M3 6h18 M9 6V3h6v3 M5 6l1 14h12l1-14 M10 10v6 M14 10v6",generic:"M5 4h14v16H5z M8 8h8 M8 12h8 M8 16h5"};
function icon(kind){const svg=document.createElementNS("http://www.w3.org/2000/svg","svg"),p=document.createElementNS(svg.namespaceURI,"path");svg.setAttribute("viewBox","0 0 24 24");svg.setAttribute("aria-hidden","true");svg.setAttribute("fill","none");svg.setAttribute("stroke","currentColor");svg.setAttribute("stroke-width","1.7");svg.setAttribute("stroke-linecap","round");svg.setAttribute("stroke-linejoin","round");p.setAttribute("d",paths[kind]);svg.append(p);return svg;}
function enhance(table){
 const body=table.tBodies[0],header=table.tHead?.rows[0];if(!body||!header||!body.id||table.dataset.connectList)return;
 table.dataset.connectList="1";
 const cols=Array.from(header.cells),labels=cols.map(c=>c.textContent.trim()),n=cols.length;
 const action=labels[n-1]==="Action"?n-1:-1;
 const specialized=body.id==="live-history-rows";const originalSearch=document.getElementById(({ "provider-list-body":"provider-list-search","e2-list":"e2-search","e3-rows":"e3-search","e4-rows":"e4-search","e5-rows":"e5-search" })[body.id]||"");const originalState=body.id==="e3-rows"?document.getElementById("e3-state-filter"):null;const state=specialized||originalState?-1:labels.findIndex(s=>/^(status|state)$/i.test(s));
 const toolbar=make("div","engage-local-list-tools"),filter=make("select"),search=make("input"),count=make("span","studio-help"),settings=make("details","engage-list-settings"),choices=make("div","engage-list-options"),summary=make("summary",null,"List Settings"),clear=make("button","studio-reset","Clear Filters"),selectedOnly=make("input");
 clear.type="button";if(specialized)clear.textContent="Clear Selection";filter.setAttribute("aria-label","Filter loaded records by status");search.type="search";search.placeholder="Filter loaded rows";search.setAttribute("aria-label","Filter loaded rows");selectedOnly.type="checkbox";count.setAttribute("aria-live","polite");
 const label=make("label","engage-selected-filter");label.append(selectedOnly,document.createTextNode("Selected only"));
 settings.append(summary,choices);
 const actions=make("details","engage-list-actions"),actionSummary=make("summary",null,"Actions"),actionItems=make("div","engage-list-action-menu");
 actions.append(actionSummary,actionItems);
 const checks=cols.map((c,i)=>{const check=make("input");check.type="checkbox";check.checked=true;check.disabled=i===0||i===action;const l=make("label");l.append(check,document.createTextNode(labels[i]));choices.append(l);check.addEventListener("change",render);return check;});
 if(body.id==="provider-list-body"&&originalSearch)toolbar.append(originalSearch);else if(!specialized&&!originalSearch)toolbar.append(search);if(state>=0)toolbar.append(filter);toolbar.append(label,clear,settings,actions,count);
 table.parentElement.before(toolbar);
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
  if(action>=0){
   actionItems.append(make("div","engage-list-action-hint",rows.length===1?"Record actions":"Select one record for record actions."));
   if(rows.length===1){
    const row=rows[0],cell=row.cells[action+1];
    for(const control of cell.querySelectorAll("button")){
     const title=control.getAttribute("aria-label")||control.title||control.textContent.trim();if(!title||control.hidden)continue;
     menuButton(title,()=>{if(row.isConnected&&rowSelection.get(row)?.checked&&!control.disabled)control.click();},control.disabled);
    }
   }
  }
 }
 function records(){return Array.from(body.rows).filter(row=>row.cells.length===n||(rowSelection.has(row)&&row.cells.length===n+1));}
 function decorate(row){
  if(!rowSelection.has(row)){
   const td=make("td","engage-select-cell"),check=make("input");check.type="checkbox";check.setAttribute("aria-label","Select row: "+row.cells[0].textContent.trim().slice(0,100));td.append(check);row.prepend(td);rowSelection.set(row,check);check.addEventListener("change",render);
  }
  if(action>=0){
   const cell=row.cells[action+1];cell.classList.add("engage-action-cell");
   for(const b of cell.querySelectorAll("button")){
    if(b.classList.contains("engage-action-icon")||b.dataset.connectIcon)continue;
    const text=b.textContent.trim();if(!text)continue;
    const kind=/^(edit|rename)$/i.test(text)?"edit":/^(view|open|preview|details)$/i.test(text)?"view":/^(delete|remove)$/i.test(text)?"delete":"generic";
    b.dataset.connectIcon=kind;b.title=text;b.setAttribute("aria-label",text);
    b.prepend(icon(kind));b.classList.add("engage-list-action");
    // Keep workflow operations readable; only familiar simple actions become icon-only.
    if(kind!=="generic")b.classList.add("engage-icon-only");
   }
  }
 }
 function render(){
  const rows=records();for(const row of rows)decorate(row);
  if(state>=0){
   const value=filter.value,values=[...new Set(rows.map(r=>r.cells[state+1].textContent.trim()).filter(Boolean))].sort();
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
   r.hidden=Boolean((q&&!text.includes(q))||(state>=0&&filter.value&&r.cells[state+1].textContent.trim()!==filter.value)||(selectedOnly.checked&&!check.checked));
   for(let i=0;i<n;i++)r.cells[i+1].hidden=!checks[i].checked;
   if(!r.hidden){visible++;if(check.checked)visibleChosen++;}
  }
  for(const row of body.rows){if(!rowSelection.has(row)&&row.cells.length===1&&row.cells[0].colSpan>1)row.cells[0].colSpan=1+checks.filter(c=>c.checked).length;}
  count.textContent=visible+" of "+rows.length+" loaded · "+chosen+" selected";
  all.checked=visible>0&&visibleChosen===visible;all.indeterminate=visibleChosen>0&&visibleChosen<visible;all.disabled=!visible;
  renderActions();
 }
 document.addEventListener("click",e=>{if(actions.open&&!actions.contains(e.target))actions.open=false;});
 actions.addEventListener("keydown",e=>{if(e.key==="Escape"){actions.open=false;actionSummary.focus();}});
 all.addEventListener("change",()=>{for(const r of records())if(!r.hidden)rowSelection.get(r).checked=all.checked;render();});
 for(const el of [search,filter,selectedOnly])el.addEventListener(el===search?"input":"change",render);
 clear.addEventListener("click",()=>{search.value="";filter.value="";if(originalSearch&&originalSearch.value){originalSearch.value="";originalSearch.dispatchEvent(new Event("input",{bubbles:true}));}if(originalState&&originalState.value){originalState.value="";originalState.dispatchEvent(new Event("change",{bubbles:true}));}selectedOnly.checked=false;for(const r of records()){const check=rowSelection.get(r);if(check)check.checked=false;}render();});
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
