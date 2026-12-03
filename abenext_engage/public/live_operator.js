(() => {
"use strict";
const id=x=>document.getElementById(x),agent=id("studio-agent"),panel=id("live-outgoing-panel"),check=id("live-outgoing-preflight"),number=id("live-outgoing-number"),permission=id("live-outgoing-permission"),charges=id("live-outgoing-charges"),status=id("live-outgoing-status"),stop=id("live-operator-stop"),stopStatus=id("live-operator-status");
if(!panel||!agent)return;
const csrf=document.querySelector('meta[name="engage-csrf"]')?.content;
let revision="",generation=0,busy=false;
function sync(){check.disabled=busy||!csrf||!revision||!number.value||!permission.checked||!charges.checked;stop.disabled=busy||!csrf;}
function reset(){generation++;revision="";number.replaceChildren();permission.checked=false;charges.checked=false;panel.hidden=true;status.textContent="";sync();}
for(const el of [number,permission,charges])el.addEventListener("change",sync);
agent.addEventListener("change",reset);
async function load(){reset();const g=generation;if(!agent.value)return;try{const r=await fetch("/api/method/abenext_engage.live_phone_api.status?"+new URLSearchParams({agent:agent.value}),{credentials:"same-origin",cache:"no-store",signal:AbortSignal.timeout(10000)});const d=(await r.json()).message;if(g!==generation||!r.ok||!d?.available||!d.revision||d.other_agent||!d.settings.outgoing||!d.checks.configuration_matches_route)return;revision=d.revision;for(const n of d.settings.allowed_numbers){const o=document.createElement("option");o.value=n;o.textContent=n;number.append(o);}panel.hidden=false;status.textContent="Local configuration check only — calling locked.";sync();}catch(_){if(g===generation)status.textContent="Configuration unavailable.";}}
async function post(method,payload){const r=await fetch("/api/method/abenext_engage.live_operator_api."+method,{method:"POST",credentials:"same-origin",cache:"no-store",headers:{"Content-Type":"application/json","X-Frappe-CSRF-Token":csrf},body:JSON.stringify(payload),signal:AbortSignal.timeout(15000)});if(!r.ok)throw Error();return (await r.json()).message;}
window.addEventListener("engage-live-config-updated",load);
check.addEventListener("click",async()=>{if(check.disabled)return;busy=true;sync();const g=generation;status.textContent="Checking destination and authorization…";try{const d=await post("outgoing_preflight",{agent:agent.value,number:number.value,revision,contact_permission:permission.checked,charges_confirmed:charges.checked});if(g===generation)status.textContent=d?.reason||"No call sent."; }catch(_){if(g===generation)status.textContent="Check not confirmed; no dispatch available.";}finally{busy=false;sync();}});
stop.addEventListener("click",async()=>{if(stop.disabled)return;busy=true;sync();stopStatus.textContent="Saving stop request…";try{const d=await post("stop",{confirmation:"DISABLE_ENGAGE_LIVE_CALLING"});stopStatus.textContent=d?.stop_requested===true?"Stop request saved. Calling remains locked. Active-call termination is not confirmed.":"Stop request unconfirmed.";}catch(_){stopStatus.textContent="Stop request unconfirmed.";}finally{busy=false;sync();}});
reset();
})();
