(() => {
"use strict";
const id=x=>document.getElementById(x),dialog=id("provider-dialog"),panel=id("common-account-panel");
if(!dialog||!panel)return;
const form=id("common-account-form"),status=id("common-account-status"),feedback=id("common-account-result"),verify=id("common-verify"),clear=id("common-clear"),csrf=document.querySelector('meta[name="engage-csrf"]')?.content;
let generation=0,row=null,active=false,enabled=false,stored=false,busy=false,remote=false;
const labels={"Telnyx":["Connection ID","API Key"],"Vonage":["API Key","API Secret"],"Plivo":["Auth ID","Auth Token"],"Bandwidth":["Account ID","Access Token"],"SignalWire":["Project ID","API Token"],"Infobip":["Account / Application ID","API Key"],"Voxtelesys":["Account / Application ID","API Key"],"Sinch":["Application Key","Application Secret"],"Bird (MessageBird)":["Workspace / Application ID","Access Key"],"Azure Communication Services":["Resource / Application ID","Access Key"],"Amazon Connect":["Instance / Account ID","Access Key Secret"]};
function sync(){form.hidden=!active;Array.from(form.elements).forEach(el=>el.disabled=!enabled||busy);verify.disabled=!enabled||busy||!row||!stored;clear.disabled=verify.disabled;}
let saved=null,provider="";
const paintSecret=window.EngageStoredSecret.bind(id("common-secret"),{kind:"account",name:()=>row?.name,stored:()=>saved?.has_secret===true,empty:""});
function fill(){
 if(saved){if(!id("common-id").value)id("common-id").value=saved.account||"";if(!id("common-number").value)id("common-number").value=saved.number||"";id("common-auth").value=saved.auth||"credential";}
 id("common-extra").placeholder=saved?.has_extra?"Saved. Enter only to replace.":"";paintSecret();
}
function badge(text){const b=Array.from(document.querySelectorAll("[data-directory-panel]")).find(p=>p.dataset.directoryPanel===provider)?.querySelector(".status-pill");if(b)b.textContent=text;}
function show(data){const ok=data.configured===true;saved=ok?data:null;panel.dataset.processState=ok?"done":"pending";status.classList.toggle("engage-verified",ok);badge(ok?(data.verified?"Verified":"Saved"):"Not connected");fill();stored=data.stored===true;remote=data.can_verify===true;verify.textContent=remote?"Verify Connection":"Check Saved Configuration";status.textContent=data.state||"Saved configuration status unavailable";sync();}
async function api(method,data={},post=false){
 let url="/api/method/abenext_engage.common_account_api."+method;
 const opts={credentials:"same-origin",cache:"no-store",headers:{"Accept":"application/json"}};
 if(post){opts.method="POST";opts.headers["Content-Type"]="application/json";opts.headers["X-Frappe-CSRF-Token"]=csrf;opts.body=JSON.stringify(data);}
 else if(Object.keys(data).length)url+="?"+new URLSearchParams(data);
 const r=await fetch(url,opts),p=await r.json();if(!r.ok||p.exc||p.exception||!("message" in p))throw Error("Unavailable");return p.message;
}
dialog.addEventListener("engage-provider-open",async e=>{
 const g=++generation,d=e.detail||{};panel.dataset.processState="pending";row=d.row||null;active=!(d.provider==="Twilio"&&d.connectionType==="Voice API")&&!!d.connectionType;enabled=false;stored=false;remote=false;verify.textContent="Check Saved Configuration";panel.hidden=!active;form.reset();feedback.textContent="";saved=null;provider=d.provider||"";fill();
 id("common-account-title").textContent=(d.provider||"Voice Provider")+" Account Configuration";
 const sip=["SIP Trunk","Existing PBX"].includes(d.connectionType),fields=sip?["SIP Username / Extension","SIP Password"]:labels[d.provider]||["Account / Application ID","API Key / Token"];
 id("common-extra-label").textContent=!sip&&["Vonage","Bandwidth"].includes(d.provider)?"Voice Application ID (required for verification)":"Additional credential (optional)";
 id("common-id-label").textContent=fields[0];id("common-secret-label").textContent=fields[1];sync();if(!active)return;
 status.textContent="Checking secure storage…";
 try{const cap=await api("capability");if(g!==generation)return;enabled=cap.enabled===true&&cap.encryption_key_format_valid===true&&window.isSecureContext&&!!csrf;
 if(!enabled){status.textContent="Secure credential setup requires existing site authorization and HTTPS. Metadata drafts can still be saved.";return;}
 if(row){const d=await api("status",{name:row.name});if(g===generation)show(d);}else status.textContent="Enter credentials or save a metadata-only draft.";
 }catch(_){if(g===generation){enabled=false;status.textContent="Secure storage unavailable; metadata-only draft allowed.";}}finally{if(g===generation)sync();}
});
dialog.addEventListener("engage-account-save-plan",e=>{
 if(panel.hidden||!active){
   // Twilio's existing listener handles its own Voice API form.
   if(!id("twilio-account-panel").hidden)return;
   e.detail.plan={apply:async()=>true,fail(){},finish(){}};return;
 }
 const intent=e.detail;intent.handled=true;
 const profile={auth:id("common-auth").value,account:id("common-id").value,secret:id("common-secret").value,extra:id("common-extra").value,number:id("common-number").value};
 const same=!!saved&&profile.auth===saved.auth&&!profile.secret&&!profile.extra&&profile.account===(saved.account||"")&&profile.number===(saved.number||"");
 const keeps=!!saved?.has_secret||!!saved?.has_extra;
 const write=!same&&(profile.auth==="ip"||[profile.account,profile.secret,profile.extra,profile.number].some(Boolean));
 if(busy||(write&&(!enabled||!id("common-consent").checked||(profile.auth==="credential"&&!keeps&&!profile.secret.trim()&&!profile.extra.trim())||(profile.auth==="ip"&&(profile.secret||profile.extra))))){feedback.textContent="Confirm authorized credentials and authentication method before saving.";return;}
 const g=generation;busy=true;sync();
 intent.plan={async apply(saved){row=saved;try{
   if(write){const d=await api("configure",{name:saved.name,expected_modified:saved.modified,profile,confirmation:"AUTHORIZE_COMMON_ACCOUNT_STORAGE"},true);if(g!==generation)return false;if(!d.saved){feedback.textContent=d.reason||"Credential save not confirmed";return false;}const current=await api("status",{name:saved.name});if(g!==generation)return false;show(current);feedback.textContent="Account saved.";}
   else if(enabled){const d=await api("status",{name:saved.name});if(g!==generation)return false;show(d);feedback.textContent=d.stored&&!d.configured?"Connection saved; previous credentials require replacement.":"Connection saved; no credential changes.";}
   else feedback.textContent="Connection metadata saved only.";
   return true;
 }catch(_){feedback.textContent="Connection saved; credential status not confirmed. Reopen before retrying.";return false;}},
 fail(){feedback.textContent="Save not confirmed. Check saved connection list."},
 finish(){busy=false;form.reset();fill();sync();}};
});
form.addEventListener("submit",e=>{e.preventDefault();if(!busy&&!id("connection-save").disabled)id("provider-form").requestSubmit(id("connection-save"));});
async function check(remove){
 if(busy||!enabled||!row||!stored)return;
 if(remove&&!await window.EngageNotice.confirm("Remove stored credentials for this connection?"))return;
 if(!remove&&remote&&!await window.EngageNotice.confirm("Authorize a read-only provider connection check? No call will be placed."))return;
 const g=generation;busy=true;panel.dataset.processState="running";sync();
 try{
   if(!remove&&remote){
     const d=await api("verify",{name:row.name,confirmation:"AUTHORIZE_COMMON_PROVIDER_READ"},true);
     if(g===generation){panel.dataset.processState=d.verified===true?"done":"error";feedback.textContent="";status.textContent=d.verified===true?"Account saved and verified":"Account saved, but the provider did not confirm it";status.classList.toggle("engage-verified",d.verified===true);badge(d.verified===true?"Verified":"Check account");window.EngageNotice.report((d.verified?"Connection check passed: ":"Not verified: ")+(d.reason||"No result"),d.verified===true?"success":"error",d.verified===true?"Connection Verified":"Verification Failed");}
   }else{
     const d=remove?await api("clear",{name:row.name,confirmation:"REMOVE_COMMON_ACCOUNT_STORAGE"},true):await api("status",{name:row.name});
     if(g===generation){show(d);feedback.textContent=remove?"Credential removal confirmed.":"";if(!remove)window.EngageNotice.report("Local encrypted storage checked. Remote adapter not available or credentials need replacement.","warning","Configuration Check");}
   }
 }catch(_){if(g===generation){panel.dataset.processState="error";if(remove)feedback.textContent="Request not confirmed; reopen connection.";else window.EngageNotice.report("Request not confirmed; reopen connection.","error","Verification Failed");}}
 finally{if(panel.dataset.processState==="running")panel.dataset.processState="pending";busy=false;sync();}
}
form.addEventListener("input",()=>{panel.dataset.processState="pending";});
form.addEventListener("change",()=>{panel.dataset.processState="pending";});
verify.addEventListener("click",()=>check(false));clear.addEventListener("click",()=>check(true));
dialog.addEventListener("cancel",e=>{if(busy)e.preventDefault();});
dialog.addEventListener("submit",e=>{if(busy&&e.target.getAttribute("method")==="dialog")e.preventDefault();});
dialog.addEventListener("close",()=>{generation++;active=false;enabled=false;stored=false;row=null;saved=null;form.reset();fill();panel.hidden=true;sync();});
})();