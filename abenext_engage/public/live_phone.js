(() => {
"use strict";
const id=x=>document.getElementById(x),agent=id("studio-agent"),check=id("live-phone-check"),save=id("live-phone-save"),controls=id("live-phone-controls"),status=id("live-phone-status"),results=id("live-phone-results");
if(!check||!agent)return;
const csrf=document.querySelector('meta[name="engage-csrf"]')?.content;
const flags=["incoming","outgoing","automatic_greeting","recording","transcript","automatic_summary"],limits=["max_seconds","daily_calls","retention_days"];
const field=k=>id("live-phone-"+k);
let revision="",generation=0,busy=false,loaded=false,report=null,policyDirty=false;
const diagnostics=new URLSearchParams(location.search).get("diagnostics")==="1";
const contact=field("contact"),numbers=field("numbers"),contactNote=field("contact-note");
let candidates=[],masterMode=false,originalNumbers="";
function button(b,state,label){if(state)b.dataset.testState=state;else delete b.dataset.testState;b.textContent=label;b.setAttribute("aria-busy",String(state==="working"));paint();}
function paint(){
 const checks=report?.checks||{}, route=Boolean(report?.route&&!report?.other_agent), policy=route&&checks.configuration_matches_route===true&&!policyDirty, runtime=policy&&report?.live_enabled===true;
 const values=[route,policy,runtime,false],messages=["Route checked","Policy saved","Runtime authorized","Call testing pending"],first=values.findIndex(v=>!v);
 values.forEach((ok,i)=>{
   const n=i+1,step=id("live-step-"+n);if(!step)return;
   const operation=i===0?check.dataset.testState:i===1?save.dataset.testState:"";
   const state=operation==="working"?"running":operation==="error"?"error":ok?"done":i===first?"current":"pending";
   step.dataset.state=state;step.querySelector(".engage-process-marker").textContent=state==="done"?"✓":state==="error"?"!":state==="running"?"":String(diagnostics?n:n===2?4:n===4?5:n);
   id("live-step-"+n+"-state").textContent=state==="done"?messages[i]:state==="running"?"Processing…":state==="error"?"Check result":state==="current"?"Next":"Pending";
 });
 if(id("live-progress-count"))id("live-progress-count").textContent=diagnostics?values.filter(Boolean).length+" of 4 completed":!agent.value?"Select an agent":runtime?"Ready for authorized call testing":policy?"Call policy saved":route?"Configure call policy":"Checking saved route";
 if(id("live-setup-link"))id("live-setup-link").hidden=runtime;
 if(id("live-policy-hint"))id("live-policy-hint").hidden=route;
 if(id("live-test-hint"))id("live-test-hint").textContent=runtime?"Authorized runtime reported. Verify destination, permission and charges before an outgoing call.":"Live calls remain locked until the required authorization is verified.";
}
controls.addEventListener("input",()=>{policyDirty=true;paint();});
controls.addEventListener("change",()=>{policyDirty=true;paint();});
function showContact(d){
 masterMode=d?.contact_master_mode===true;
 candidates=masterMode?(d.contact_candidates||[]):[];
 originalNumbers=numbers.value;
 field("contact-group").hidden=!masterMode;
 numbers.readOnly=masterMode;
 field("numbers-label").textContent=masterMode?"Approved mobile (from Contacts)":"Approved numbers (E.164, one per line)";
 contact.replaceChildren(new Option("Keep saved approval / select contact",""),...candidates.map(r=>new Option(r.label+" · "+r.number,r.name)));
 contact.value="";
 contactNote.textContent=masterMode?(candidates.some(r=>r.number===originalNumbers)?"Existing approval is unchanged. Select a contact only to review or change the draft.":"Saved approval does not match a listed active contact. Select the correct master contact; no automatic authorization."):"";
}
contact.addEventListener("change",()=>{
 if(!masterMode)return;
 const chosen=candidates.find(r=>r.name===contact.value);
 numbers.value=chosen?chosen.number:originalNumbers;
 contactNote.textContent=chosen?(chosen.number===originalNumbers?"Selected contact matches the saved approved number.":"New destination draft. Separate owner acceptance is required before live calls."):"Existing saved approval preserved.";
 policyDirty=true;paint();
});
function numberVisibility(){id("live-phone-number-group").hidden=!(field("incoming_mode").value==="approved"||field("outgoing_mode").value==="approved");}
for(const k of ["incoming_mode","outgoing_mode"])field(k).addEventListener("change",numberVisibility);
function sync(){check.disabled=busy||!agent.value;save.disabled=busy||!loaded||!csrf;for(const el of controls.querySelectorAll("input,textarea,select"))el.disabled=busy;}
function reset(){generation++;loaded=false;revision="";report=null;policyDirty=false;controls.hidden=true;results.replaceChildren();status.textContent="Check the selected agent for live configuration.";button(check,"","Check Live Setup");button(save,"","Save Live Configuration Draft");sync();}
function renderChecks(d){results.replaceChildren();
for(const [key,value] of Object.entries(d.checks||{})){const p=document.createElement("p");const na=(d.live_enabled===true&&((key==="approved_engage_entitlement"&&d.authorization_mode==="local-owner")||(key==="standalone_owner_authorization"&&d.authorization_mode==="central")));if(!na)p.dataset.ready=String(value);p.textContent=(na?"Not applicable: ":value?"Ready: ":"Pending: ")+key.replaceAll("_"," ");results.append(p);}
if(d.media_health){const p=document.createElement("p");p.dataset.ready=String(d.media_health.service_reachable&&d.media_health.version_match);p.textContent="Media Service: "+d.media_health.reason+(d.media_health.service_version?" · v"+d.media_health.service_version:"");results.prepend(p);}
if(d.activation){const p=document.createElement("p");p.dataset.ready=String(d.activation.available===true);p.textContent="Activation: "+d.activation.reason;results.append(p);}
if(d.route){const p=document.createElement("p");p.textContent=[d.route.provider,d.route.ai_provider,d.route.number,d.route.model,d.route.voice,d.route.language].join(" · ");results.prepend(p);}
}
function render(d){report=d;policyDirty=false;loaded=false;controls.hidden=true;results.replaceChildren();status.textContent=d?.reason||"Setup unavailable.";if(!d?.available){paint();return;}
renderChecks(d);
if(!d.route||d.other_agent){if(d.other_agent)status.textContent="A configuration already belongs to another agent. Operator review required.";paint();return;}
revision=d.revision;for(const k of flags)field(k).checked=d.settings[k]===true;for(const k of limits){const input=field(k),bounds=d.field_limits?.[k];if(bounds){input.min=String(bounds.min);input.max=String(bounds.max);}else{input.removeAttribute("min");input.removeAttribute("max");}input.value=d.settings[k];}field("numbers").value=d.settings.allowed_numbers.join("\n");field("blocked").value=d.settings.blocked_numbers.join("\n");for(const k of ["incoming_mode","outgoing_mode"])field(k).value=d.settings[k];showContact(d);numberVisibility();loaded=true;controls.hidden=false;paint();window.dispatchEvent(new Event("engage-live-config-updated"));
}
async function api(method,payload){const options={credentials:"same-origin",cache:"no-store",redirect:"error",signal:AbortSignal.timeout(20000)};let url="/api/method/abenext_engage.live_phone_api."+method;if(method==="save"){options.method="POST";options.headers={"Content-Type":"application/json","X-Frappe-CSRF-Token":csrf};options.body=JSON.stringify(payload);}else url+="?"+new URLSearchParams(payload);const r=await fetch(url,options);if(!r.ok)throw Error();return (await r.json()).message;}
agent.addEventListener("change",()=>{reset();if(agent.value&&!busy)check.click();});
window.addEventListener("engage-live-authorization-refreshed",async()=>{
 if(busy||!loaded||policyDirty||!agent.value)return;
 const g=generation,a=agent.value,rev=revision;
 try{
   const d=await api("status",{agent:a});
   if(g!==generation||a!==agent.value||busy||policyDirty||rev!==revision)return;
   if(!d?.available||d.revision!==rev||d.other_agent){reset();return;}
   report=d;status.textContent=d.reason;renderChecks(d);paint();
 }catch(_){
   if(g===generation&&!policyDirty&&report){report={...report,live_enabled:false,dispatch_available:false};results.textContent="Runtime readiness refresh not confirmed.";paint();}
 }
});
check.addEventListener("click",async()=>{if(check.disabled)return;const g=generation;busy=true;loaded=false;sync();button(check,"working","Checking Live Setup…");status.textContent="Checking local configuration…";try{const d=await api("status",{agent:agent.value});if(g!==generation)return;render(d);if(d?.route&&!d.other_agent){if(id("live-step-2"))id("live-step-2").open=true;}else if(diagnostics&&id("live-step-3"))id("live-step-3").open=true;button(check,d?.route?"success":"warning",d?.route?"Saved Route Checked · Recheck":"Route Not Ready · Recheck");}catch(_){if(g===generation){loaded=false;report=null;controls.hidden=true;results.replaceChildren();button(check,"error","Check Failed · Recheck");status.textContent="Live configuration check unavailable. Select the agent again or refresh the workspace.";}}finally{busy=false;sync();if(g!==generation&&agent.value)check.click();}});
save.addEventListener("click",async()=>{if(save.disabled)return;const g=generation;const settings={};for(const k of flags)settings[k]=field(k).checked;for(const k of limits){const input=field(k),n=Number(input.value);if(!input.value.trim()||!Number.isSafeInteger(n)||!input.checkValidity()){input.reportValidity();status.textContent="Enter a valid whole number for "+k.replaceAll("_"," ")+ ".";return;}settings[k]=n;}settings.allowed_numbers=field("numbers").value.split(/\r?\n/).map(x=>x.trim()).filter(Boolean);settings.blocked_numbers=field("blocked").value.split(/\r?\n/).map(x=>x.trim()).filter(Boolean);for(const k of ["incoming_mode","outgoing_mode"])settings[k]=field(k).value;busy=true;sync();button(save,"working","Saving Configuration…");try{const d=await api("save",{agent:agent.value,settings,revision,approved_contact:masterMode?contact.value:"",confirmation:"SAVE_LIVE_CONFIGURATION_DRAFT"});if(g!==generation)return;if(d?.saved===true){render(d);if(id(diagnostics?"live-step-3":"live-step-4"))id(diagnostics?"live-step-3":"live-step-4").open=true;button(save,"success","Configuration Draft Saved");}else{loaded=false;status.textContent=d?.reason||"Draft not confirmed. Recheck setup.";button(save,"error","Save Not Confirmed");}}catch(_){if(g===generation){loaded=false;status.textContent="Save not confirmed. Recheck before retrying.";button(save,"error","Save Not Confirmed");}}finally{busy=false;sync();if(g!==generation&&agent.value)check.click();}});
reset();if(agent.value)check.click();
})();
