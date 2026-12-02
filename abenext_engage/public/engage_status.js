(() => {
"use strict";
// Only operation feedback paragraphs, never table cells or transcript containers.
function classify(value){
 const text=String(value||"").trim().toLowerCase();
 if(!text)return "";
 if(/^(playback (stopped|paused)|recording discarded|local audio discarded|microphone is off|conversation context cleared)/.test(text))return "stopped";
 if(/\b(not confirmed|unconfirmed|uncertain|not verified|unverified|not accepted|not tested|pending|locked|cooldown|not enabled|requires? authorization|before retrying|not created|unreadable|not available|not applied)\b/.test(text))return "warning";
 if(/\b(failed|failure|error|unavailable|permission denied|invalid)\b/.test(text))return "error";
 if(/^(loading|checking|saving|deleting|removing|processing|verifying|running|requesting|recording locally|listening|sending|generating|importing|uploading|extracting|playing|testing|waiting for|connecting to)\b/.test(text))return "working";
 if(/^(audio received|response received|playback completed|local recording ready|saved|configuration saved|preferences saved|follow-up created|draft generated|exchange saved|ai exchange saved|existing event returned|existing ai exchange|replay returned existing record|new fictional inbox record|synthetic callback|connection check passed|provider accepted test send|account metadata verified|local route checked|model access verified|account configuration removed|credentials removed|credential removal confirmed)\b/.test(text)||/\b(checks passed|lifecycle passed|schema checks passed)\b/.test(text))return "success";
 if(/\b(required|too short|blocked|paused|missing|not configured|not ready|rejected)\b/.test(text))return "warning";
 return "";
}
if(typeof module==="object"&&module.exports){module.exports=classify;return;}
const selector='p[role="status"],p[aria-live="polite"]';
function update(node){
 const state=classify(node.textContent);
 if(state)node.dataset.engageStatus=state;else delete node.dataset.engageStatus;
}
function scan(node){
 if(node.nodeType!==1)return;
 if(node.matches(selector))update(node);
 node.querySelectorAll(selector).forEach(update);
}
function init(){
 if(!document.body)return;
 scan(document.body);
 const observer=new MutationObserver(records=>{
  const targets=new Set();
  for(const record of records){
   const element=record.target.nodeType===1?record.target:record.target.parentElement;
   const status=element?.closest(selector);
   if(status)targets.add(status);
   for(const added of record.addedNodes)scan(added);
  }
  targets.forEach(update);
 });
 observer.observe(document.body,{subtree:true,childList:true,characterData:true});
}
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init,{once:true});else init();
})();
