(() => {
"use strict";
const id=x=>document.getElementById(x),agent=id("studio-agent"),check=id("live-phone-check"),save=id("live-phone-save"),controls=id("live-phone-controls"),status=id("live-phone-status"),results=id("live-phone-results");
if(!check||!agent)return;
const csrf=document.querySelector('meta[name="engage-csrf"]')?.content;
const flags=["incoming","outgoing","automatic_greeting","recording","transcript","automatic_summary"],limits=["max_seconds","daily_calls","retention_days"];
const field=k=>id("live-phone-"+k);
let revision="",generation=0,busy=false,loaded=false;
function button(b,state,label){if(state)b.dataset.testState=state;else delete b.dataset.testState;b.textContent=label;b.setAttribute("aria-busy",String(state==="working"));}
function numberVisibility(){id("live-phone-number-group").hidden=!(field("incoming_mode").value==="approved"||field("outgoing_mode").value==="approved");}
for(const k of ["incoming_mode","outgoing_mode"])field(k).addEventListener("change",numberVisibility);
function sync(){check.disabled=busy||!agent.value;save.disabled=busy||!loaded||!csrf;for(const el of controls.querySelectorAll("input,textarea,select"))el.disabled=busy;}
function reset(){generation++;loaded=false;revision="";controls.hidden=true;results.replaceChildren();status.textContent="Check the selected agent for live configuration.";button(check,"","Check Live Setup");button(save,"","Save Live Configuration Draft");sync();}
function render(d){loaded=false;controls.hidden=true;results.replaceChildren();status.textContent=d?.reason||"Setup unavailable.";if(!d?.available)return;
for(const [key,value] of Object.entries(d.checks||{})){const p=document.createElement("p");p.dataset.ready=String(value);p.textContent=(value?"Ready: ":"Pending: ")+key.replaceAll("_"," ");results.append(p);}
if(d.media_health){const p=document.createElement("p");p.dataset.ready=String(d.media_health.service_reachable&&d.media_health.version_match);p.textContent="Media Service: "+d.media_health.reason+(d.media_health.service_version?" · v"+d.media_health.service_version:"");results.prepend(p);}
if(d.activation){const p=document.createElement("p");p.dataset.ready=String(d.activation.available===true);p.textContent="Activation: "+d.activation.reason;results.append(p);}
if(d.route){const p=document.createElement("p");p.textContent=[d.route.provider,d.route.ai_provider,d.route.number,d.route.model,d.route.voice,d.route.language].join(" · ");results.prepend(p);}
if(!d.route||d.other_agent){if(d.other_agent)status.textContent="A configuration already belongs to another agent. Operator review required.";return;}
revision=d.revision;for(const k of flags)field(k).checked=d.settings[k]===true;for(const k of limits)field(k).value=d.settings[k];field("numbers").value=d.settings.allowed_numbers.join("\n");field("blocked").value=d.settings.blocked_numbers.join("\n");for(const k of ["incoming_mode","outgoing_mode"])field(k).value=d.settings[k];numberVisibility();loaded=true;controls.hidden=false;window.dispatchEvent(new Event("engage-live-config-updated"));
}
async function api(method,payload){const options={credentials:"same-origin",cache:"no-store",redirect:"error",signal:AbortSignal.timeout(20000)};let url="/api/method/abenext_engage.live_phone_api."+method;if(method==="save"){options.method="POST";options.headers={"Content-Type":"application/json","X-Frappe-CSRF-Token":csrf};options.body=JSON.stringify(payload);}else url+="?"+new URLSearchParams(payload);const r=await fetch(url,options);if(!r.ok)throw Error();return (await r.json()).message;}
agent.addEventListener("change",reset);
check.addEventListener("click",async()=>{if(check.disabled)return;const g=generation;busy=true;loaded=false;sync();button(check,"working","Checking Live Setup…");status.textContent="Checking local configuration…";try{const d=await api("status",{agent:agent.value});if(g!==generation)return;render(d);button(check,d?.route?"success":"warning",d?.route?"Saved Route Checked · Recheck":"Route Not Ready · Recheck");}catch(_){if(g===generation){reset();button(check,"error","Check Failed · Recheck");status.textContent="Live configuration check unavailable.";}}finally{busy=false;sync();}});
save.addEventListener("click",async()=>{if(save.disabled)return;const g=generation;const settings={};for(const k of flags)settings[k]=field(k).checked;for(const k of limits)settings[k]=Number(field(k).value);settings.allowed_numbers=field("numbers").value.split(/\r?\n/).map(x=>x.trim()).filter(Boolean);settings.blocked_numbers=field("blocked").value.split(/\r?\n/).map(x=>x.trim()).filter(Boolean);for(const k of ["incoming_mode","outgoing_mode"])settings[k]=field(k).value;busy=true;sync();button(save,"working","Saving Configuration…");try{const d=await api("save",{agent:agent.value,settings,revision,confirmation:"SAVE_LIVE_CONFIGURATION_DRAFT"});if(g!==generation)return;if(d?.saved===true){render(d);button(save,"success","Configuration Draft Saved");}else{loaded=false;status.textContent=d?.reason||"Draft not confirmed. Recheck setup.";button(save,"error","Save Not Confirmed");}}catch(_){if(g===generation){loaded=false;status.textContent="Save not confirmed. Recheck before retrying.";button(save,"error","Save Not Confirmed");}}finally{busy=false;sync();}});
reset();
})();
