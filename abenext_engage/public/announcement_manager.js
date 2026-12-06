(() => {
"use strict";
const id=x=>document.getElementById(x),agent=id("studio-agent"),panel=id("announcement-manager"),load=id("announcement-load"),fields=id("announcement-fields"),status=id("announcement-status"),save=id("announcement-save"),audio=id("announcement-audio"),file=id("announcement-file");
if(!agent||!panel)return;
const csrf=document.querySelector('meta[name="engage-csrf"]')?.content;
const keys=["country","locale","provider","voice","gender"],roles=["human_requested","unrecognized","no_answer","complex_query"];
let revision="",generation=0,loaded=false,busy=false,objectUrl=null,dirty=false,customFile=null,customHash=null;
function clearAudio(){customFile=null;customHash=null;id("announcement-reviewed").checked=false;id("announcement-owned").checked=false;id("announcement-download").hidden=true;id("announcement-download").removeAttribute("href");audio.pause();audio.removeAttribute("src");audio.load();if(objectUrl)URL.revokeObjectURL(objectUrl);objectUrl=null;file.value="";id("announcement-file-status").textContent="Select a WAV for local preview or protected review upload.";}
function sync(){load.disabled=busy||!agent.value;for(const el of fields.querySelectorAll("input,select,textarea,button"))el.disabled=busy;save.disabled=busy||!loaded||!csrf;for(const k of ["detect","generate"])id("announcement-"+k).disabled=busy||!loaded||!revision||dirty||!csrf;id("announcement-generate").disabled ||= !["Microsoft Azure","OpenAI","ElevenLabs","Google Cloud","Amazon Polly"].includes(id("announcement-provider").value)||!id("announcement-charge").checked;const ready=loaded&&!!revision&&!dirty&&!busy&&!!csrf;const manual=ready&&id("announcement-provider").value==="Manual WAV";id("announcement-upload").disabled=!manual||!customFile||!id("announcement-owned").checked;id("announcement-preview-saved").disabled=!ready;id("announcement-delete-saved").disabled=!ready||!customHash;id("announcement-approve").disabled=!ready||!customHash||!id("announcement-reviewed").checked;}
function reset(){generation++;revision="";loaded=false;fields.hidden=true;clearAudio();status.textContent="Select an agent and load its announcement draft.";sync();}
function render(d){clearAudio();id("announcement-review-status").textContent="";revision=d.revision;dirty=false;id("announcement-charge").checked=false;for(const k of keys)id("announcement-"+k).value=d.settings[k];for(const r of roles)id("announcement-"+r).value=d.settings.scripts[r];loaded=true;fields.hidden=false;}
async function request(method,payload){let url="/api/method/abenext_engage.announcement_manager_api."+method;const opt={credentials:"same-origin",cache:"no-store",redirect:"error",signal:AbortSignal.timeout(30000)};if(method!=="status"){opt.method="POST";opt.headers={"Content-Type":"application/json","X-Frappe-CSRF-Token":csrf};opt.body=JSON.stringify(payload);}else url+="?"+new URLSearchParams(payload);const response=await fetch(url,opt);if(!response.ok)throw Error();return (await response.json()).message;}
load.addEventListener("click",async()=>{if(load.disabled)return;const g=++generation;busy=true;loaded=false;fields.hidden=true;clearAudio();sync();status.textContent="Loading…";try{const d=await request("status",{agent:agent.value});if(g!==generation)return;if(!d?.available)throw Error();render(d);status.textContent="Draft loaded. No live activation.";}catch(_){if(g===generation)status.textContent="Could not load draft.";}finally{busy=false;sync();}});
save.addEventListener("click",async()=>{if(save.disabled)return;const g=generation,settings=Object.fromEntries(keys.map(k=>[k,id("announcement-"+k).value.trim()]));settings.scripts=Object.fromEntries(roles.map(r=>[r,id("announcement-"+r).value.trim()]));busy=true;sync();status.textContent="Saving…";try{const d=await request("save",{agent:agent.value,settings,revision,confirmation:"SAVE_ANNOUNCEMENT_DRAFT"});if(g!==generation)return;if(!d?.saved){loaded=false;status.textContent=d?.reason||"Save not confirmed.";return;}render(d);status.textContent="Announcement draft saved. Provider and language support not verified.";}catch(_){if(g===generation){loaded=false;status.textContent="Save unconfirmed. Reload before retrying.";}}finally{busy=false;sync();}});
file.addEventListener("change",()=>{const chosen=file.files?.[0];clearAudio();if(!chosen){sync();return;}if(!/\.wav$/i.test(chosen.name)||chosen.size<44||chosen.size>330001){id("announcement-file-status").textContent="Select a WAV file up to 330 KB.";sync();return;}customFile=chosen;objectUrl=URL.createObjectURL(chosen);audio.src=objectUrl;sync();id("announcement-file-status").textContent="Local preview: "+chosen.name+". Format, duration, ownership and approval must still be verified.";});
for(const k of [...keys,...roles])id("announcement-"+k).addEventListener("input",()=>{dirty=true;clearAudio();sync();id("announcement-review-status").textContent="Save changes before review.";});
id("announcement-charge").addEventListener("change",sync);
id("announcement-role").addEventListener("change",()=>{clearAudio();sync();id("announcement-review-status").textContent="";});
async function review(method,confirmation){
 const g=generation,role=id("announcement-role").value;
 busy=true;clearAudio();sync();id("announcement-charge").checked=false;id("announcement-review-status").textContent="Processing review…";
 try{
  const d=await request(method,{agent:agent.value,revision,role,confirmation});
  if(g!==generation)return;
  if(method==="detect_language"){
   id("announcement-review-status").textContent=d?.state==="detected"?"Detected language: "+d.language+(d.matches_locale?" · matches saved locale":" · differs from saved locale; review before generating"):(d?.state==="uncertain"?"Language uncertain; use longer reviewed text.":"Local detector unavailable.");
  }else{
   if(!d?.generated)throw Error(d?.reason||"Generation unconfirmed.");
   const bytes=Uint8Array.from(atob(d.audio_b64),x=>x.charCodeAt(0));
   if(bytes.length>330000||!bytes.length)throw Error("Invalid review audio");
   customHash=d.sha256;objectUrl=URL.createObjectURL(new Blob([bytes],{type:"audio/wav"}));audio.src=objectUrl;
   const link=id("announcement-download");link.href=objectUrl;link.download=role+"-review.wav";link.hidden=false;
   id("announcement-review-status").textContent="Generated "+Number(d.seconds).toFixed(2)+"s · SHA256 "+d.sha256+" · private review saved; not live-approved.";
  }
 }catch(e){if(g===generation)id("announcement-review-status").textContent=method==="generate_voice"?"Generation not confirmed. Reconcile charges before retrying.":"Language review unavailable.";}
 finally{busy=false;sync();}
}
id("announcement-detect").addEventListener("click",()=>{if(!id("announcement-detect").disabled)review("detect_language","DETECT_SAVED_REVIEW_LANGUAGE");});
id("announcement-generate").addEventListener("click",()=>{if(!id("announcement-generate").disabled)review("generate_voice","GENERATE_ONE_REVIEW_WAV_AND_AUTHORIZE_CHARGES");});
id("announcement-owned").addEventListener("change",sync);
async function customAction(method){
 const g=generation,role=id("announcement-role").value,chosen=customFile,hash=customHash;
 busy=true;clearAudio();sync();id("announcement-review-status").textContent="Processing custom WAV…";
 try{
  const payload={agent:agent.value,revision,role};
  if(method==="upload_custom_wav"){
   if(!chosen||chosen.size>330000)throw Error("Invalid WAV size");
   const bytes=new Uint8Array(await chosen.arrayBuffer());let binary="";
   for(let i=0;i<bytes.length;i+=8192)binary+=String.fromCharCode(...bytes.subarray(i,i+8192));
   payload.audio_b64=btoa(binary);payload.confirmation="STORE_OWNED_CUSTOM_REVIEW_WAV";
  }else if(method==="preview_custom_wav"){payload.confirmation="PREVIEW_CUSTOM_REVIEW_WAV";}
  else{payload.sha256=hash;payload.confirmation="DELETE_CUSTOM_REVIEW_WAV";}
  if(g!==generation)return;
  const d=await request(method,payload);if(g!==generation)return;
  if(method==="delete_custom_wav"){
   if(!d?.deleted)throw Error("Delete not confirmed");
   id("announcement-review-status").textContent="Custom review WAV deleted.";
  }else{
   if(!(method==="upload_custom_wav"?d?.saved:d?.available))throw Error(d?.reason||"Review unavailable");
   const bytes=method==="upload_custom_wav"?new Uint8Array(await chosen.arrayBuffer()):Uint8Array.from(atob(d.audio_b64),x=>x.charCodeAt(0));
   if(g!==generation)return;
   if(!bytes.length||bytes.length>330000)throw Error("Invalid review WAV");
   customHash=d.sha256;objectUrl=URL.createObjectURL(new Blob([bytes],{type:"audio/wav"}));audio.src=objectUrl;
   const link=id("announcement-download");link.href=objectUrl;link.download=role+"-custom-review.wav";link.hidden=false;
   id("announcement-review-status").textContent="Saved private review · "+Number(d.seconds).toFixed(2)+"s · SHA256 "+d.sha256+(d.quality_reviewed?" · quality review recorded; not live-approved.":" · quality review pending; not live-approved.");
  }
 }catch(e){if(g===generation)id("announcement-review-status").textContent="Custom WAV action not confirmed. Check the current saved draft and WAV format.";}
 finally{busy=false;sync();}
}
for(const [button,method] of [["upload","upload_custom_wav"],["preview-saved","preview_custom_wav"],["delete-saved","delete_custom_wav"]]){
 const el=id("announcement-"+button);el.addEventListener("click",()=>{if(!el.disabled){if(method==="delete_custom_wav"&&!window.confirm("Delete this exact saved review WAV?"))return;customAction(method);}});
}
id("announcement-reviewed").addEventListener("change",sync);
id("announcement-approve").addEventListener("click",async()=>{
 if(id("announcement-approve").disabled)return;
 const g=generation,role=id("announcement-role").value,hash=customHash;
 busy=true;id("announcement-reviewed").checked=false;sync();
 id("announcement-review-status").textContent="Recording quality review…";
 try{
  const d=await request("approve_review_wav",{agent:agent.value,revision,role,sha256:hash,confirmation:"I_LISTENED_AND_REVIEWED_EXACT_ANNOUNCEMENT"});
  if(g!==generation)return;
  if(!d?.quality_reviewed||d.sha256!==hash)throw Error();
  id("announcement-review-status").textContent="Quality review recorded · "+d.review_digest+" · no live activation.";
 }catch(_){if(g===generation)id("announcement-review-status").textContent="Review not confirmed. Reload the saved WAV before retrying.";}
 finally{busy=false;sync();}
});
agent.addEventListener("change",reset);window.addEventListener("pagehide",clearAudio);reset();
})();
