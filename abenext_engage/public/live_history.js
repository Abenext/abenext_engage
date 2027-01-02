(() => {
"use strict";
const id=x=>document.getElementById(x),refresh=id("live-history-refresh"),rows=id("live-history-rows"),status=id("live-history-status"),artifact=id("live-history-artifact");
if(!refresh)return;
const csrf=document.querySelector('meta[name="engage-csrf"]')?.content;let url=null,revision=0,records=[];const search=id('live-history-search'),direction=id('live-history-direction'),carrier=id('live-history-carrier'),count=id('live-history-count');
function clear(){if(url)URL.revokeObjectURL(url);url=null;artifact.replaceChildren();}
async function view(request,kind){const r=++revision;clear();status.textContent="Loading private artifact…";try{const res=await fetch("/api/method/abenext_engage.live_history_api.artifact",{method:"POST",credentials:"same-origin",cache:"no-store",headers:{"Content-Type":"application/json","X-Frappe-CSRF-Token":csrf},body:JSON.stringify({request_id:request,kind,confirmation:"VIEW_PRIVATE_LIVE_ARTIFACT"})});const d=(await res.json()).message;if(r!==revision)return;if(!res.ok||d?.available!==true)throw Error();if(kind.endsWith("_audio")){url=URL.createObjectURL(new Blob([Uint8Array.from(atob(d.content),x=>x.charCodeAt(0))],{type:"audio/wav"}));const a=document.createElement("audio");a.controls=true;a.src=url;artifact.append(a);}else{const p=document.createElement("pre");p.style.whiteSpace="pre-wrap";p.textContent=d.content;artifact.append(p);}status.textContent="Private artifact loaded. Do not share without authorization.";}catch(_){if(r===revision)status.textContent="Artifact unavailable or expired.";}}
const commitmentFeedback=new Map();
let commitmentBusy=false;
async function commitmentApi(method,params){
 const res=await fetch("/api/method/abenext_engage.live_history_api."+method,{method:"POST",credentials:"same-origin",cache:"no-store",headers:{"Content-Type":"application/json","X-Frappe-CSRF-Token":csrf},body:JSON.stringify(params)});
 const data=await res.json();if(!res.ok||data.exc||data.exception||!data.message)throw Error("Review unavailable");return data.message;
}
async function createTasks(row){
 if(commitmentBusy||!csrf||row.summary_state!=="commitment_draft")return;
 const note=(text,kind)=>{commitmentFeedback.set(row.request,{text,kind});render();};
 commitmentBusy=true;note("Checking AI commitment…","working");let submitted=false;
 try{
  const result=await commitmentApi("commitment_preview",{request_id:row.request,confirmation:"REVIEW_CONSENTED_AI_COMMITMENT"});
  if(!result.available){note(result.reason||"Draft unavailable.","warning");return;}
  const d=result.draft;if(!d||!result.approval_digest)throw Error("Invalid draft");
  const text="Review AI-proposed follow-up for "+result.contact+". Purpose: "+d.subject+
   ". Date: "+d.due_date+" "+d.due_time+" ("+d.timezone+"). Caller evidence: "+d.caller_quote+
   ". Confirm only if the conversation evidence really establishes this agreement. The approved purpose and schedule will be saved as internal tasks. No call will be scheduled or sent.";
  if(!await window.EngageNotice.confirm(text,"Create reviewed follow-up")){commitmentFeedback.delete(row.request);return;}
  note("Creating internal tasks…","working");submitted=true;
  const saved=await commitmentApi("create_commitment",{request_id:row.request,approval_digest:result.approval_digest,confirmation:"CREATE_REVIEWED_AI_COMMITMENT_AND_FOLLOWUP"});
  if(!saved.created&&!saved.already_created)throw Error("Task creation unconfirmed");
  note("Follow-up created. No call authorized.","success");
 }catch(_){note(submitted?"Creation not confirmed. Check Follow-ups before retrying.":"Draft review unavailable. Check retained evidence and consent settings.","warning");}
 finally{commitmentBusy=false;render();}
}
function localTime(value){const d=new Date(value);if(isNaN(d))return "—";const two=n=>String(n).padStart(2,"0");return d.getFullYear()+"-"+two(d.getMonth()+1)+"-"+two(d.getDate())+" "+two(d.getHours())+":"+two(d.getMinutes());}
const PLAIN={"completed":"Completed","no-answer":"No answer","busy":"Busy","failed":"Failed","canceled":"Cancelled","outgoing":"Outgoing","incoming":"Incoming"};
function cell(tr,text){const td=document.createElement("td");td.textContent=text??"—";tr.append(td);return td;}
const icons={transcript:"M5 3h10l4 4v14H5z M15 3v5h4 M8 12h8 M8 16h8",received_audio:"M9 18V6l12-3v12 M9 18a3 3 0 1 1-6 0 3 3 0 0 1 6 0 M21 15a3 3 0 1 1-6 0 3 3 0 0 1 6 0",sent_audio:"M4 12h3l4-6v12l-4-6H4 M15 8a6 6 0 0 1 0 8 M18 5a10 10 0 0 1 0 14",summary:"M4 4h16v16H4z M8 8h8 M8 12h8 M8 16h5"};
function symbol(kind){const svg=document.createElementNS("http://www.w3.org/2000/svg","svg"),p=document.createElementNS(svg.namespaceURI,"path");svg.setAttribute("viewBox","0 0 24 24");svg.setAttribute("aria-hidden","true");svg.setAttribute("fill","none");svg.setAttribute("stroke","currentColor");svg.setAttribute("stroke-width","1.7");svg.setAttribute("stroke-linecap","round");svg.setAttribute("stroke-linejoin","round");p.setAttribute("d",icons[kind]);svg.append(p);return svg;}
function render(){
 rows.replaceChildren();const query=search.value.trim().toLowerCase();
 const visible=records.filter(r=>(!direction.value||r.direction===direction.value)&&(!carrier.value||r.carrier_status===carrier.value)&&(!query||[localTime(r.created),new Date(r.created).toLocaleString(),r.direction,r.state,r.carrier_status,r.summary_state,r.duration_seconds].join(" ").toLowerCase().includes(query)));
 count.textContent=visible.length+" of "+records.length+" calls";
 for(const row of visible){
  const tr=document.createElement("tr");for(const v of [localTime(row.created),row.direction,row.state,row.carrier_status,row.duration_seconds==null?"Unknown":String(row.duration_seconds)+" s",row.summary_state==="commitment_draft"?"AI commitment draft":row.summary_state])cell(tr,v);
  const feedback=commitmentFeedback.get(row.request);
  if(feedback){const note=document.createElement("div");note.className="engage-callback-reason";note.dataset.kind=feedback.kind;note.setAttribute("aria-live","polite");note.textContent=feedback.text;tr.lastElementChild.append(note);}
  const actions=cell(tr,"");const group=document.createElement("div");group.className="engage-row-actions";group.setAttribute("role","group");group.setAttribute("aria-label","Private call artifacts");
  for(const [kind,label,ok] of [["transcript","Transcript",row.transcript_available],["received_audio","Caller audio",row.received_audio],["sent_audio","Agent audio",row.sent_audio],["summary","Summary draft",["draft","commitment_draft"].includes(row.summary_state)]]){
   if(!ok)continue;const b=document.createElement("button");b.type="button";b.className="engage-action-icon";b.title=label;b.setAttribute("aria-label",label);b.append(symbol(kind));b.disabled=!csrf;b.addEventListener("click",()=>view(row.request,kind));group.append(b);
  }
  if(row.summary_state==="commitment_draft"&&feedback?.kind!=="success"){
   const b=document.createElement("button");b.type="button";b.className="studio-reset";b.textContent="Review AI Follow-up";b.disabled=!csrf||commitmentBusy;b.addEventListener("click",()=>createTasks(row));group.append(b);
  }
  if(!group.children.length)actions.textContent="—";else actions.append(group);rows.append(tr);
 }
 if(!visible.length){const tr=document.createElement("tr");const td=cell(tr,records.length?"No calls match these filters.":"No live calls recorded.");td.colSpan=7;rows.append(tr);}
}
function filters(){revision++;clear();render();}
search.addEventListener("input",filters);direction.addEventListener("change",filters);carrier.addEventListener("change",filters);
id("live-history-reset").addEventListener("click",()=>{search.value="";direction.value="";carrier.value="";filters();});
async function load(){const r=++revision;clear();refresh.disabled=true;records=[];rows.replaceChildren();count.textContent="";for(const el of [search,direction,carrier,id("live-history-reset")])el.disabled=true;status.textContent="Loading live history…";try{
 const res=await fetch("/api/method/abenext_engage.live_history_api.history",{credentials:"same-origin",cache:"no-store",signal:AbortSignal.timeout(20000)});
 const d=(await res.json()).message;if(r!==revision)return;if(!res.ok||!Array.isArray(d?.rows))throw Error();
 records=d.rows;for(const [select,key] of [[direction,"direction"],[carrier,"carrier_status"]]){const previous=select.value;select.replaceChildren(new Option(key==="direction"?"All directions":"All results",""));for(const value of [...new Set(records.map(x=>x[key]).filter(x=>typeof x==="string"&&x))].sort())select.append(new Option(PLAIN[value]||value,value));select.value=[...select.options].some(x=>x.value===previous)?previous:"";}
 render();status.textContent=records.length?"":"No live calls recorded.";
 }catch(_){if(r===revision)status.textContent="Live history unavailable.";}finally{refresh.disabled=false;for(const el of [search,direction,carrier,id("live-history-reset")])el.disabled=false;}}
refresh.addEventListener("click",load);window.addEventListener("pagehide",()=>{revision++;clear();});load();
})();
