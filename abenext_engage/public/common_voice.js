(() => {
"use strict";
function testState(button,state,label){if(state)button.dataset.testState=state;else delete button.dataset.testState;button.textContent=label;button.setAttribute("aria-busy",String(state==="working"));}

const id=x=>document.getElementById(x),agent=id("studio-agent"),run=id("common-voice-run"),stop=id("common-voice-stop"),replay=id("common-voice-replay"),consent=id("common-voice-consent"),audio=id("common-voice-audio"),status=id("common-voice-status");
if(!run||!agent||!replay)return;
const csrf=document.querySelector('meta[name="engage-csrf"]')?.content;
let ready=false,busy=false,checking=false,revision=0,url=null;
const panel=id("studio-common-test");
function playbackState(value){if(panel)panel.dataset.playback=value;}
function sync(){run.disabled=!ready||busy||checking||!consent.checked||!csrf;stop.disabled=!url||busy;replay.disabled=!url||busy;consent.disabled=busy;agent.disabled=busy||agent.options.length<2;}
function discard(){audio.pause();audio.removeAttribute("src");audio.load();audio.hidden=true;if(url)URL.revokeObjectURL(url);url=null;playbackState("idle");}
function stopPlayback(){if(!url)return;audio.pause();try{audio.currentTime=0;}catch(_){}playbackState("stopped");status.textContent="Playback stopped. Replay the existing audio without a new AI request.";sync();}
async function replayPlayback(){if(!url||busy)return;try{audio.currentTime=0;await audio.play();if(!url||audio.paused)return;playbackState("playing");status.textContent="Playing the existing voice sample. No new AI request.";}catch(_){status.textContent="Use the audio player's Play button to listen again.";}}
async function api(method,payload){
const options={credentials:"same-origin",cache:"no-store",headers:{Accept:"application/json"}};
let path="/api/method/abenext_engage.common_voice_api."+method;
if(method==="run"){options.method="POST";options.headers["Content-Type"]="application/json";options.headers["X-Frappe-CSRF-Token"]=csrf;options.body=JSON.stringify(payload);}else path+="?"+new URLSearchParams(payload);
const r=await fetch(path,options),d=await r.json();if(!r.ok||d.exc||d.exception||!d.message)throw Error("Unavailable");return d.message;
}
async function checkCapability(current){
if(!agent.value)return;
checking=true;ready=false;sync();
try{const r=await api("capability",{agent:agent.value});if(current!==revision)return;ready=r.ready===true;status.textContent=r.reason+(url?" Existing audio remains available for replay.":"");}catch(_){if(current===revision)status.textContent="Voice capability unavailable. "+(url?"Existing audio remains available.":"");}finally{if(current===revision){checking=false;sync();}}
}
async function refresh(){const current=++revision;testState(run,"","Verify Agent Voice");ready=false;checking=false;consent.checked=false;discard();sync();if(!agent.value){status.textContent="Select a saved agent.";return;}await checkCapability(current);}
agent.addEventListener("change",refresh);consent.addEventListener("change",()=>{sync();if(consent.checked&&!busy)checkCapability(revision);});stop.addEventListener("click",stopPlayback);replay.addEventListener("click",replayPlayback);
audio.addEventListener("play",()=>{if(url&&!busy&&!audio.paused){playbackState("playing");status.textContent="Playing the existing voice sample. No new AI request.";}});
audio.addEventListener("pause",()=>{if(url&&!busy&&audio.paused&&!audio.ended&&audio.currentTime>0){playbackState("stopped");status.textContent="Playback paused. Use Play or Replay Voice to listen again.";}});
audio.addEventListener("ended",()=>{if(url&&!busy&&audio.ended){playbackState("stopped");status.textContent="Playback completed. Replay Voice is available.";}});
run.addEventListener("click",async()=>{if(run.disabled)return;const current=revision,selected=agent.value;busy=true;ready=false;audio.pause();sync();testState(run,"working","Verifying Agent Voice…");status.textContent="Running authorized voice check…";try{const result=await api("run",{agent:selected,confirmation:"AUTHORIZE_AGENT_VOICE_TEST"});if(current!==revision)return;if(result.verified!==true){testState(run,"error","Voice Not Verified");status.textContent=(result.reason||"Voice test failed.")+(url?" Previous audio remains available.":"");window.EngageNotice?.report(status.textContent);return;}const next=URL.createObjectURL(new Blob([Uint8Array.from(atob(result.audio),c=>c.charCodeAt(0))],{type:"audio/wav"}));discard();url=next;audio.src=url;audio.hidden=false;testState(run,"success","Agent Voice Verified");status.textContent="Audio received. Play or replay to check voice quality.";window.EngageNotice?.report(status.textContent,"success");}catch(_){if(current===revision){testState(run,"error","Voice Not Confirmed");status.textContent="Voice test not confirmed."+(url?" Previous audio remains available.":"");window.EngageNotice?.report(status.textContent);}}finally{busy=false;consent.checked=false;sync();}});
window.addEventListener("pagehide",()=>{revision++;discard();});
})();
