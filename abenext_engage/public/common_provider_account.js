(() => {
"use strict";
const id=x=>document.getElementById(x),dialog=id("provider-dialog"),panel=id("common-account-panel");
if(!dialog||!panel)return;
const form=id("common-account-form"),status=id("common-account-status"),feedback=id("common-account-result"),verify=id("common-verify"),clear=id("common-clear"),csrf=document.querySelector('meta[name="engage-csrf"]')?.content;
let generation=0,row=null,active=false,enabled=false,stored=false,busy=false;
const labels={"Telnyx":["Connection ID","API Key"],"Vonage":["Application ID","Private Key"],"Plivo":["Auth ID","Auth Token"],"Bandwidth":["Account / Application ID","API Password / Token"],"SignalWire":["Project ID","API Token"],"Infobip":["Account / Application ID","API Key"],"Voxtelesys":["Account / Application ID","API Key"],"Sinch":["Application Key","Application Secret"],"Bird (MessageBird)":["Workspace / Application ID","Access Key"],"Azure Communication Services":["Resource / Application ID","Access Key"],"Amazon Connect":["Instance / Account ID","Access Key Secret"]};
function sync(){form.hidden=!active;Array.from(form.elements).forEach(el=>el.disabled=!enabled||busy);verify.disabled=!enabled||busy||!row||!stored;clear.disabled=verify.disabled;}
function show(data){stored=data.stored===true;status.textContent=data.state||"Saved configuration status unavailable";sync();}
async function api(method,data={},post=false){
 let url="/api/method/abenext_engage.common_account_api."+method;
 const opts={credentials:"same-origin",cache:"no-store",headers:{"Accept":"application/json"}};
 if(post){opts.method="POST";opts.headers["Content-Type"]="application/json";opts.headers["X-Frappe-CSRF-Token"]=csrf;opts.body=JSON.stringify(data);}
 else if(Object.keys(data).length)url+="?"+new URLSearchParams(data);
 const r=await fetch(url,opts),p=await r.json();if(!r.ok||p.exc||p.exception||!("message" in p))throw Error("Unavailable");return p.message;
}
dialog.addEventListener("engage-provider-open",async e=>{
 const g=++generation,d=e.detail||{};row=d.row||null;active=!(d.provider==="Twilio"&&d.connectionType==="Voice API")&&!!d.connectionType;enabled=false;stored=false;panel.hidden=!active;form.reset();feedback.textContent="";
 id("common-account-title").textContent=(d.provider||"Voice Provider")+" Account Configuration";
 const sip=["SIP Trunk","Existing PBX"].includes(d.connectionType),fields=sip?["SIP Username / Extension","SIP Password"]:labels[d.provider]||["Account / Application ID","API Key / Token"];
 id("common-id-label").textContent=fields[0];id("common-secret-label").textContent=fields[1];sync();if(!active)return;
 status.textContent="Checking secure storage…";
 try{const cap=await api("capability");if(g!==generation)return;enabled=cap.enabled===true&&cap.encryption_key_format_valid===true&&window.isSecureContext&&!!csrf;
 if(!enabled){status.textContent="Secure credential setup requires existing site authorization and HTTPS. Metadata drafts can still be saved.";return;}
 if(row)show(await api("status",{name:row.name}));else status.textContent="Enter credentials or save a metadata-only draft.";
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
 const write=profile.auth==="ip"||[profile.account,profile.secret,profile.extra,profile.number].some(Boolean);
 if(busy||(write&&(!enabled||!id("common-consent").checked||(profile.auth==="credential"&&!profile.secret.trim()&&!profile.extra.trim())||(profile.auth==="ip"&&(profile.secret||profile.extra))))){feedback.textContent="Confirm authorized credentials and authentication method before saving.";return;}
 const g=generation;busy=true;sync();
 intent.plan={async apply(saved){row=saved;try{
   if(write){const d=await api("configure",{name:saved.name,expected_modified:saved.modified,profile,confirmation:"AUTHORIZE_COMMON_ACCOUNT_STORAGE"},true);if(g!==generation)return false;if(!d.saved){feedback.textContent=d.reason||"Credential save not confirmed";return false;}show(d);feedback.textContent="Credentials saved securely. Provider access not verified.";}
   else if(enabled){const d=await api("status",{name:saved.name});if(g!==generation)return false;show(d);feedback.textContent=d.stored&&!d.configured?"Connection saved; previous credentials require replacement.":"Connection saved; no credential changes.";}
   else feedback.textContent="Connection metadata saved only.";
   return true;
 }catch(_){feedback.textContent="Connection saved; credential status not confirmed. Reopen before retrying.";return false;}},
 fail(){feedback.textContent="Save not confirmed. Check saved connection list."},
 finish(){busy=false;form.reset();sync();}};
});
form.addEventListener("submit",e=>{e.preventDefault();if(!busy&&!id("connection-save").disabled)id("provider-form").requestSubmit(id("connection-save"));});
async function check(remove){if(busy||!enabled||!row||!stored)return;if(remove&&!window.confirm("Remove stored credentials for this connection?"))return;const g=generation;busy=true;sync();try{const d=remove?await api("clear",{name:row.name,confirmation:"REMOVE_COMMON_ACCOUNT_STORAGE"},true):await api("status",{name:row.name});if(g===generation){show(d);feedback.textContent=remove?"Credential removal confirmed.":"Local encrypted storage checked. No network verification or call performed.";}}catch(_){if(g===generation)feedback.textContent="Request not confirmed; reopen connection."; }finally{busy=false;sync();}}
verify.addEventListener("click",()=>check(false));clear.addEventListener("click",()=>check(true));
dialog.addEventListener("cancel",e=>{if(busy)e.preventDefault();});
dialog.addEventListener("submit",e=>{if(busy&&e.target.getAttribute("method")==="dialog")e.preventDefault();});
dialog.addEventListener("close",()=>{generation++;active=false;enabled=false;stored=false;row=null;form.reset();panel.hidden=true;sync();});
})();