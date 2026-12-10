(() => {
"use strict";
const id=x=>document.getElementById(x),agent=id("studio-agent"),panel=id("live-renewal-panel");
if(!agent||!panel)return;
const csrf=document.querySelector('meta[name="engage-csrf"]')?.content,refresh=id("live-renewal-refresh"),renew=id("live-renewal-confirm"),message=id("live-renewal-message");
let report=null,busy=false,generation=0;
function paint(){
 const d=report;
 id("live-renewal-state").textContent=d?.stop_requested?"Stopped":d?.live_enabled?"Authorized · Online":d?.expired===true?"Expired":d?.expired===false?"Approved · Service pending":"Unavailable";
 id("live-renewal-expiry").textContent=d?.expires?new Date(d.expires).toLocaleString():"—";
 id("live-renewal-service").textContent=d?.runtime_reachable?(d.runtime_version_match?"Online":"Version mismatch"):"Offline";
 id("live-renewal-active").textContent=d?.active_calls??"Unknown";
 id("live-renewal-scope").textContent=d?.number?d.number+" · "+d.daily_calls+" calls/day · "+d.max_seconds+" seconds/call · "+d.consent_language+" consent":"Select the accepted saved agent.";
 renew.disabled=busy||!csrf||d?.available!==true;refresh.disabled=busy;
}
async function api(method,data,post=false){
 let url="/api/method/abenext_engage.live_operator_api."+method;
 const opts={credentials:"same-origin",cache:"no-store",redirect:"error",signal:AbortSignal.timeout(20000)};
 if(post){opts.method="POST";opts.headers={"Content-Type":"application/json","X-Frappe-CSRF-Token":csrf};opts.body=JSON.stringify(data);}
 else url+="?"+new URLSearchParams(data);
 const response=await fetch(url,opts),result=await response.json();
 if(!response.ok||result.exc||result.exception||!result.message)throw Error("Renewal unavailable");
 return result.message;
}
async function load(){
 if(busy)return;
 const g=++generation;busy=true;report=null;paint();message.textContent="Checking owner authorization…";
 try{const d=await api("renewal_status",{agent:agent.value||""});if(g!==generation)return;report=d;message.textContent=d.reason;}
 catch(_){if(g===generation)message.textContent="Authorization status unavailable.";}
 finally{busy=false;paint();if(g!==generation)load();}
}
refresh.addEventListener("click",async()=>{await load();window.dispatchEvent(new Event("engage-live-authorization-refreshed"));});
agent.addEventListener("change",()=>{generation++;report=null;paint();load();});
window.addEventListener("engage-live-config-updated",load);
renew.addEventListener("click",async()=>{
 if(renew.disabled)return;
 const d=report,a=agent.value,g=generation;
 const text="Authorize one new 90-minute session for the same approved number "+d.number+
 ". Existing limits: "+d.daily_calls+" calls/day, "+d.max_seconds+" seconds per call. "+d.consent_language+
 " consent remains required. Each actual call needs separate recipient permission and charges approval. No call is started by renewal. Confirm as site owner.";
 if(!await window.EngageNotice.confirm(text,"Renew live authorization"))return;
 if(busy||g!==generation||a!==agent.value)return;
 busy=true;paint();message.textContent="Saving explicit owner authorization…";
 try{
  const saved=await api("renew_authorization",{agent:a,acceptance:d.acceptance,expected_until:d.expires||"",confirmation:"RENEW_SAME_OWNER_ROUTE_90_MINUTES"},true);
  report=null;message.textContent=saved.reason||"Refresh status to verify.";
 }catch(_){report=null;message.textContent="Renewal not confirmed. Refresh before retrying.";}
 finally{busy=false;paint();await load();window.dispatchEvent(new Event("engage-live-authorization-refreshed"));}
});
paint();load();
})();
