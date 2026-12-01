(() => {
"use strict";
const id=x=>document.getElementById(x),agent=id("studio-agent"),run=id("common-voice-run"),stop=id("common-voice-stop"),consent=id("common-voice-consent"),audio=id("common-voice-audio"),status=id("common-voice-status");
if(!run||!agent)return;
const csrf=document.querySelector('meta[name="engage-csrf"]')?.content;
let ready=false,busy=false,revision=0,url=null;
function sync(){run.disabled=!ready||busy||!consent.checked||!csrf;stop.disabled=!url;agent.disabled=busy||agent.options.length<2;}
function discard(){audio.pause();audio.removeAttribute("src");audio.load();audio.hidden=true;if(url)URL.revokeObjectURL(url);url=null;}
async function api(method,payload){
const options={credentials:"same-origin",cache:"no-store",headers:{Accept:"application/json"}};
let path="/api/method/abenext_engage.common_voice_api."+method;
if(method==="run"){options.method="POST";options.headers["Content-Type"]="application/json";options.headers["X-Frappe-CSRF-Token"]=csrf;options.body=JSON.stringify(payload);}else path+="?"+new URLSearchParams(payload);
const r=await fetch(path,options),d=await r.json();if(!r.ok||d.exc||d.exception||!d.message)throw Error("Unavailable");return d.message;
}
async function refresh(){const current=++revision;ready=false;consent.checked=false;discard();sync();if(!agent.value){status.textContent="Select a saved agent.";return;}try{const r=await api("capability",{agent:agent.value});if(current!==revision)return;ready=r.ready===true;status.textContent=r.reason;}catch(_){if(current===revision)status.textContent="Voice capability unavailable.";}finally{sync();}}
agent.addEventListener("change",refresh);consent.addEventListener("change",sync);stop.addEventListener("click",()=>{discard();sync();});
run.addEventListener("click",async()=>{if(run.disabled)return;busy=true;ready=false;sync();status.textContent="Running authorized voice test…";try{const result=await api("run",{agent:agent.value,confirmation:"AUTHORIZE_AGENT_VOICE_TEST"});if(result.verified!==true){status.textContent=result.reason||"Voice test failed.";window.EngageNotice?.report(status.textContent);return;}url=URL.createObjectURL(new Blob([Uint8Array.from(atob(result.audio),c=>c.charCodeAt(0))],{type:"audio/wav"}));audio.src=url;audio.hidden=false;status.textContent="Audio received. Play to check voice quality.";window.EngageNotice?.report(status.textContent,"success");}catch(_){status.textContent="Voice test not confirmed.";window.EngageNotice?.report(status.textContent);}finally{busy=false;consent.checked=false;sync();}});
window.addEventListener("pagehide",discard);
})();