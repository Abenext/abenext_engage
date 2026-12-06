(() => {
"use strict";
const id=x=>document.getElementById(x),agent=id("studio-agent"),load=id("transfer-draft-load"),fields=id("transfer-draft-fields"),status=id("transfer-draft-status"),rows=id("transfer-draft-rows"),add=id("transfer-draft-add"),save=id("transfer-draft-save");
if(!agent||!load)return;
const csrf=document.querySelector('meta[name="engage-csrf"]')?.content;
const kinds={mobile:"Mobile",landline:"Landline", "3cx":"3CX",sip:"SIP",pbx:"IP PBX",queue:"Call Queue"};
const triggers=["human_requested","unrecognized","no_answer","complex_query"];
let revision="",generation=0,busy=false,loaded=false;
function sync(){load.disabled=busy||!agent.value;for(const el of fields.querySelectorAll("input,select,button"))el.disabled=busy;save.disabled=busy||!loaded||!csrf;add.disabled=busy||rows.children.length>=10;}
function reset(){generation++;revision="";loaded=false;fields.hidden=true;rows.replaceChildren();status.textContent="Load the selected agent's transfer draft.";sync();}
function row(d={kind:"mobile",label:"",destination:""}){
const box=document.createElement("div");box.className="studio-grid";
const kind=document.createElement("select");kind.setAttribute("aria-label","Destination type");
for(const [value,label] of Object.entries(kinds)){const o=document.createElement("option");o.value=value;o.textContent=label;kind.append(o);}
kind.value=d.kind;
const label=document.createElement("input");label.placeholder="Representative / department";label.setAttribute("aria-label","Destination label");label.maxLength=60;label.value=d.label;
const dest=document.createElement("input");dest.setAttribute("aria-label","Destination");dest.maxLength=64;dest.value=d.destination;
function hint(){dest.placeholder=["mobile","landline"].includes(kind.value)?"+ international number":"Approved PBX route reference";}
kind.addEventListener("change",hint);hint();
function move(delta){if(busy)return;const other=delta<0?box.previousElementSibling:box.nextElementSibling;if(other){if(delta<0)rows.insertBefore(box,other);else rows.insertBefore(other,box);}}
for(const el of [kind,label,dest])box.append(el);
for(const [name,fn] of [["Move up",()=>move(-1)],["Move down",()=>move(1)],["Remove",()=>{if(!busy){box.remove();sync();}}]]){const button=document.createElement("button");button.type="button";button.className="studio-reset";button.textContent=name;button.addEventListener("click",fn);box.append(button);}
box.read=()=>({kind:kind.value,label:label.value.trim(),destination:dest.value.trim()});rows.append(box);
}
function render(d){revision=d.revision;const s=d.settings;id("transfer-draft-enabled").checked=s.enabled;id("transfer-draft-strategy").value=s.strategy;id("transfer-draft-attempts").value=s.failed_attempts;id("transfer-draft-timeout").value=s.ring_timeout;for(const t of triggers)id("transfer-trigger-"+t).checked=s.triggers.includes(t);rows.replaceChildren();s.destinations.forEach(row);loaded=true;fields.hidden=false;}
async function request(method,payload){let url="/api/method/abenext_engage.transfer_draft_api."+method;const opt={credentials:"same-origin",cache:"no-store",redirect:"error",signal:AbortSignal.timeout(20000)};if(method==="save"){opt.method="POST";opt.headers={"Content-Type":"application/json","X-Frappe-CSRF-Token":csrf};opt.body=JSON.stringify(payload);}else url+="?"+new URLSearchParams(payload);const response=await fetch(url,opt);if(!response.ok)throw Error();return (await response.json()).message;}
load.addEventListener("click",async()=>{if(load.disabled)return;const g=++generation;busy=true;loaded=false;fields.hidden=true;sync();status.textContent="Loading transfer draft…";try{const d=await request("status",{agent:agent.value});if(g!==generation)return;if(!d?.available)throw Error();render(d);status.textContent="Draft loaded. Live transfer remains unavailable.";}catch(_){if(g===generation)status.textContent="Could not load transfer draft.";}finally{busy=false;sync();}});
add.addEventListener("click",()=>{if(!add.disabled){row();sync();}});
save.addEventListener("click",async()=>{if(save.disabled)return;const g=generation;const settings={enabled:id("transfer-draft-enabled").checked,strategy:id("transfer-draft-strategy").value,failed_attempts:Number(id("transfer-draft-attempts").value),ring_timeout:Number(id("transfer-draft-timeout").value),triggers:triggers.filter(t=>id("transfer-trigger-"+t).checked),destinations:Array.from(rows.children,x=>x.read())};busy=true;sync();status.textContent="Saving transfer draft…";try{const d=await request("save",{agent:agent.value,revision,settings,confirmation:"SAVE_TRANSFER_CONFIGURATION_DRAFT"});if(g!==generation)return;if(!d?.saved){loaded=false;status.textContent=d?.reason||"Save not confirmed.";return;}render(d);status.textContent="Transfer draft saved. No live transfer enabled.";}catch(_){if(g===generation){loaded=false;status.textContent="Save unconfirmed. Reload before retrying.";}}finally{busy=false;sync();}});
agent.addEventListener("change",reset);reset();
})();
