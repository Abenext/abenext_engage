(() => {
"use strict";
const id=x=>document.getElementById(x),agent=id("studio-agent"),check=id("live-license-check"),save=id("live-license-save"),verify=id("live-license-verify"),key=id("live-license-key"),secret=id("live-license-secret"),status=id("live-license-status"),config=id("live-license-config"),digest=id("live-license-digest"),results=id("live-license-results"),approve=id("live-license-approve"),consent=id("live-license-consent"),charge=id("live-license-charge"),review=id("live-license-review");
if(!check||!agent)return;
const standalone=agent.hasAttribute("data-license-standalone");
const csrf=document.querySelector('meta[name="engage-csrf"]')?.content;
let busy=false,generation=0,ready=false,stored=false,eligible=false,verified=false;
function state(el,s,t){if(s)el.dataset.testState=s;else delete el.dataset.testState;el.textContent=t;el.setAttribute("aria-busy",String(s==="working"));}
function sync(){check.disabled=busy||!agent.value;save.disabled=busy||!csrf||!ready||!key.value||!secret.value;verify.disabled=busy||!csrf||!stored||!digest.value;key.disabled=secret.disabled=busy;approve.disabled=busy||!csrf||!stored||!eligible||!verified||!consent.checked||!charge.checked;consent.disabled=charge.disabled=busy||!eligible;}
function reset(){generation++;ready=stored=eligible=verified=false;consent.checked=charge.checked=false;review.textContent="";key.value=secret.value=digest.value="";config.hidden=true;results.replaceChildren();status.textContent="Check the saved agent and central license setup.";sync();}
agent.addEventListener("change",reset);window.addEventListener("engage-live-config-updated",()=>{reset();if(new URLSearchParams(location.search).get("diagnostics")==="1"&&!check.disabled)check.click();});
for(const el of [key,secret])el.addEventListener("input",sync);
for(const el of [consent,charge])el.addEventListener("change",sync);
async function api(method,body){let url="/api/method/abenext_engage.engage_license_api."+method;const options={credentials:"same-origin",cache:"no-store",redirect:"error",signal:AbortSignal.timeout(20000)};if(method==="status")url+="?"+new URLSearchParams(body);else{options.method="POST";options.headers={"Content-Type":"application/json","X-Frappe-CSRF-Token":csrf};options.body=JSON.stringify(body);}const res=await fetch(url,options);if(!res.ok)throw Error();return (await res.json()).message;}
function render(d){ready=d.central_configured===true;stored=d.credentials_saved===true;digest.value=d.route_digest||"";config.hidden=false;verified=false;eligible=d.central_mode===true&&d.media_ready===true&&!!d.review;consent.checked=charge.checked=false;review.textContent=d.review?Object.entries(d.review).map(([k,v])=>k.replaceAll("_"," ")+": "+String(v)).join(" · "):"";status.textContent=(ready?"Central trust configuration found. ":"Central trust configuration missing. ")+(stored?"Credentials saved. ":"Credentials not configured. ")+(digest.value?(d.owner_accepted?"Exact route owner approval found.":"Exact route requires owner approval."):"Save current live configuration first.");}
async function action(el,method,body){if(el.disabled)return;const g=generation;busy=true;sync();state(el,"working","Checking…");try{const d=await api(method,{agent:agent.value,...body});if(g!==generation)return;if(method==="status"){render(d);state(el,"success","Setup Checked · Recheck");}else if(method==="configure"){if(d.saved){render(d);state(el,"success","Credentials Saved");}else{status.textContent=d.reason;state(el,"error","Save Not Confirmed");}}else if(method==="approve_route"){verified=false;consent.checked=charge.checked=false;status.textContent=d.reason;state(el,d.approved?"success":"error",d.approved?"Route Approved":"Approval Not Confirmed");window.dispatchEvent(new Event("engage-live-authorization-refreshed"));}else{verified=d.verified===true;results.replaceChildren();status.textContent=d.reason;for(const [k,v] of Object.entries(d.checks||{})){const p=document.createElement("p");p.textContent=(v?"Ready: ":"Pending: ")+k.replaceAll("_"," ");results.append(p);}state(el,d.verified?"success":"error",d.verified?"Signed Grant Verified":"Grant Not Confirmed");}}catch(_){if(g===generation){status.textContent="Request not confirmed. Calling remains locked.";state(el,"error","Retry");}}finally{if(method==="configure")key.value=secret.value="";busy=false;sync();}}
check.addEventListener("click",()=>action(check,"status",{}));
save.addEventListener("click",()=>action(save,"configure",{api_key:key.value,api_secret:secret.value,confirmation:"SAVE_ENGAGE_CENTRAL_CREDENTIALS"}));
verify.addEventListener("click",()=>action(verify,"verify",{confirmation:"VERIFY_ENGAGE_GRANT"}));
approve.addEventListener("click",async()=>{if(approve.disabled)return;const g=generation,d=digest.value;if(!await window.EngageNotice.confirm("Approve this exact licensed route? Incoming calls may be accepted if enabled; outgoing calls still require recipient permission."))return;if(g!==generation||d!==digest.value||approve.disabled)return;await action(approve,"approve_route",{route_digest:d,confirmation:"APPROVE_SIGNED_CENTRAL_ROUTE",consent_accepted:consent.checked,charges_accepted:charge.checked});});
async function loadStandaloneAgents(){
  if(!standalone)return;
  agent.disabled=true;
  status.textContent="Loading saved AI agents…";
  try{
    const res=await fetch("/api/method/abenext_engage.agent_api.list_agents",{credentials:"same-origin",cache:"no-store",headers:{"Accept":"application/json"}});
    const data=await res.json();
    if(!res.ok||data.exc||data.exception||!Array.isArray(data.message))throw Error("Unavailable");
    agent.replaceChildren(new Option("Select AI Agent",""));
    data.message.forEach(row=>agent.add(new Option(row.agent_name||"Unnamed Agent",row.name)));
    agent.disabled=false;
    status.textContent=data.message.length?"Select the saved AI agent for the licensed live route.":"No saved AI agents found.";
  }catch(_){
    agent.replaceChildren(new Option("Agent list unavailable",""));
    status.textContent="AI Agent list unavailable. Refresh after checking the AI Agents module.";
  }
  sync();
}
reset();
loadStandaloneAgents();
})();
