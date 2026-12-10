(() => {
"use strict";
const id=x=>document.getElementById(x),agent=id("studio-agent"),check=id("live-license-check"),save=id("live-license-save"),verify=id("live-license-verify"),key=id("live-license-key"),secret=id("live-license-secret"),status=id("live-license-status"),config=id("live-license-config"),digest=id("live-license-digest"),results=id("live-license-results");
if(!check||!agent)return;
const csrf=document.querySelector('meta[name="engage-csrf"]')?.content;
let busy=false,generation=0,ready=false,stored=false;
function state(el,s,t){if(s)el.dataset.testState=s;else delete el.dataset.testState;el.textContent=t;el.setAttribute("aria-busy",String(s==="working"));}
function sync(){check.disabled=busy||!agent.value;save.disabled=busy||!csrf||!ready||!key.value||!secret.value;verify.disabled=busy||!csrf||!stored||!digest.value;key.disabled=secret.disabled=busy;}
function reset(){generation++;ready=stored=false;key.value=secret.value=digest.value="";config.hidden=true;results.replaceChildren();status.textContent="Check the saved agent and central license setup.";sync();}
agent.addEventListener("change",reset);window.addEventListener("engage-live-config-updated",reset);
for(const el of [key,secret])el.addEventListener("input",sync);
async function api(method,body){let url="/api/method/abenext_engage.engage_license_api."+method;const options={credentials:"same-origin",cache:"no-store",redirect:"error",signal:AbortSignal.timeout(20000)};if(method==="status")url+="?"+new URLSearchParams(body);else{options.method="POST";options.headers={"Content-Type":"application/json","X-Frappe-CSRF-Token":csrf};options.body=JSON.stringify(body);}const res=await fetch(url,options);if(!res.ok)throw Error();return (await res.json()).message;}
function render(d){ready=d.central_configured===true;stored=d.credentials_saved===true;digest.value=d.route_digest||"";config.hidden=false;status.textContent=(ready?"Central trust configuration found. ":"Central trust configuration missing. ")+(stored?"Credentials saved. ":"Credentials not configured. ")+(digest.value?(d.owner_accepted?"Exact route owner approval found.":"Exact route requires owner approval."):"Save current live configuration first.");}
async function action(el,method,body){if(el.disabled)return;const g=generation;busy=true;sync();state(el,"working","Checking…");try{const d=await api(method,{agent:agent.value,...body});if(g!==generation)return;if(method==="status"){render(d);state(el,"success","Setup Checked · Recheck");}else if(method==="configure"){if(d.saved){render(d);state(el,"success","Credentials Saved");}else{status.textContent=d.reason;state(el,"error","Save Not Confirmed");}}else{results.replaceChildren();status.textContent=d.reason;for(const [k,v] of Object.entries(d.checks||{})){const p=document.createElement("p");p.textContent=(v?"Ready: ":"Pending: ")+k.replaceAll("_"," ");results.append(p);}state(el,d.verified?"success":"error",d.verified?"Signed Grant Verified":"Grant Not Confirmed");}}catch(_){if(g===generation){status.textContent="Request not confirmed. Calling remains locked.";state(el,"error","Retry");}}finally{if(method==="configure")key.value=secret.value="";busy=false;sync();}}
check.addEventListener("click",()=>action(check,"status",{}));
save.addEventListener("click",()=>action(save,"configure",{api_key:key.value,api_secret:secret.value,confirmation:"SAVE_ENGAGE_CENTRAL_CREDENTIALS"}));
verify.addEventListener("click",()=>action(verify,"verify",{confirmation:"VERIFY_ENGAGE_GRANT"}));
reset();
})();
