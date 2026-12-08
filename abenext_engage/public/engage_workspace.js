(() => {
"use strict";
const id=x=>document.getElementById(x);
const make=(tag,cls,text)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(text!==undefined)n.textContent=text;return n;};
// Section counts are not readiness claims. Preserve original controls, IDs,
// visibility, handlers and all permission and safety checks.
let sequence=0;
function bindAccordion(root){
 const steps=Array.from(root.querySelectorAll(".engage-process-step")).filter(step=>step.closest(".engage-process")===root);
 const name="engage-process-"+(++sequence);
 function openOnly(step){for(const other of steps)if(other!==step)other.open=false;step.open=true;}
 steps.forEach(step=>{
   step.setAttribute("name",name);
   step.addEventListener("toggle",()=>{if(step.open)openOnly(step);});
   step.addEventListener("invalid",()=>openOnly(step),true);
 });
 function refresh(){
   const visible=steps.filter(step=>!step.hidden);
   steps.forEach(step=>step.classList.toggle("engage-last-step",visible.at(-1)===step));
 }
 const observer=new MutationObserver(refresh);
 steps.forEach(step=>observer.observe(step,{attributes:true,attributeFilter:["hidden"]}));
 const first=steps.find(step=>step.open&&!step.hidden);if(first)openOnly(first);refresh();
 return {openOnly,refresh};
}
function group(title,definitions){
 const panels=definitions.map(([name,description,label])=>({panel:id(name),description,label})).filter(({panel})=>panel&&panel.querySelector(":scope > h3,:scope > h4")&&!panel.dataset.engageWrapped);
 if(!panels.length)return;
 const root=make("div","engage-process engage-section-workflow"),head=make("div","engage-process-heading");
 head.append(make("strong",null,title),make("span",null,panels.length+" sections"));root.append(head);panels[0].panel.before(root);
 const items=[];
 panels.forEach(({panel,description,label},i)=>{
   const heading=panel.querySelector(":scope > h3,:scope > h4"),name=label||heading.textContent.trim();
   const details=make("details","engage-process-step"),summary=make("summary"),marker=make("span","engage-process-marker",String(i+1)),copy=make("span","engage-process-copy"),arrow=make("span","engage-process-arrow","›"),body=make("div","engage-process-body");
   marker.setAttribute("aria-hidden","true");arrow.setAttribute("aria-hidden","true");
   copy.append(make("strong",null,name),make("small",null,description));
   summary.append(marker,copy,arrow);details.append(summary,body);root.append(details);body.append(panel);
   panel.dataset.engageWrapped="1";heading.classList.add("engage-step-original-heading");
   details.open=i===0&&!panel.hidden;items.push({panel,details,marker});
 });
 const accordion=bindAccordion(root);
 // Only explicit test outcomes count; opening a section or checking consent never passes it.
 const testControls={"studio-local-mic":"mic-start","studio-common-test":"common-voice-run","studio-turn":"turn-stop","studio-gui-check":"gui-check-run"};
 const voiceGroup=title==="Voice testing & preview";
 const trackedTests=[];
 if(voiceGroup){
   root.classList.add("engage-voice-progress");
   for(const {panel,details} of items){
     const button=id(testControls[panel.id]);
     const summary=details.querySelector("summary"),label=make("span","engage-process-state");
     summary.insertBefore(label,summary.lastElementChild);
     if(!button){label.textContent="Manual test";continue;}
     trackedTests.push(panel);
     const syncTest=()=>{
       const state=button.dataset.testState;
       panel.dataset.processState=state==="success"?"done":state==="working"?"running":state==="error"?"error":"pending";
       label.textContent=state==="success"?(panel.id==="studio-local-mic"?"Recording ready":panel.id==="studio-common-test"?"Voice sample verified":panel.id==="studio-turn"?"Response received":"Checks passed"):state==="working"?"Processing…":state==="error"?"Check result":"Not tested";
     };
     new MutationObserver(syncTest).observe(button,{attributes:true,attributeFilter:["data-test-state"]});
     syncTest();
   }
 }
 function visible(){
   const shown=items.filter(({panel})=>!panel.hidden);
   items.forEach(({panel,details})=>{details.hidden=panel.hidden;if(panel.hidden)details.open=false;});
   if(shown.length&&!shown.some(item=>item.details.open)&&!shown.some(item=>item.wasVisible))accordion.openOnly(shown[0].details);
   items.forEach(item=>{item.wasVisible=!item.panel.hidden;});accordion.refresh();
   const tracked=shown.some(({panel})=>panel.dataset.processState);
   const first=shown.find(({panel})=>panel.dataset.processState!=="done");
   shown.forEach(({panel,details,marker},i)=>{
     const raw=panel.dataset.processState;const state=raw&&raw!=="pending"?raw:(tracked?(panel===first?.panel?"current":"pending"):"");
     if(voiceGroup&&!trackedTests.includes(panel))delete details.dataset.state;
     else if(state)details.dataset.state=state;else delete details.dataset.state;
     marker.textContent=state==="done"?"✓":state==="error"?"!":state==="running"?"":String(i+1);
   });
   if(voiceGroup){
     const checks=trackedTests.filter(panel=>!panel.hidden);
     head.lastChild.textContent=checks.filter(panel=>panel.dataset.processState==="done").length+" of "+checks.length+" browser tests completed · "+(shown.length-checks.length)+" manual";
   }else head.lastChild.textContent=tracked?shown.filter(({panel})=>panel.dataset.processState==="done").length+" of "+shown.length+" completed":shown.length+" sections";
   root.hidden=!shown.length;
 }
 const observer=new MutationObserver(visible);
 items.forEach(({panel})=>observer.observe(panel,{attributes:true,attributeFilter:["hidden","data-process-state"]}));
 visible();
}
// Keep the existing submit and native dialog-cancel behavior, but put the
// record actions together like Connect. The form attribute preserves validation.
function alignRecordActions(){
 for(const prefix of ["e2","e3","e4","e5"]){
   const form=id(prefix+"-form"),save=id(prefix+"-save"),dialog=id(prefix+"-dialog");
   const footer=dialog?.querySelector(".provider-dialog-footer"),cancel=footer?.querySelector('form[method="dialog"] button');
   if(!form||!save||!footer||!cancel||save.form!==form)continue;
   const oldParent=save.parentElement;
   save.setAttribute("form",form.id);footer.classList.add("engage-record-actions");footer.prepend(save);cancel.textContent="Cancel";
   if(oldParent?.classList.contains("studio-buttons")&&!oldParent.children.length)oldParent.hidden=true;
 }
}
function init(){
 alignRecordActions();
 for(const root of document.querySelectorAll(".engage-process"))bindAccordion(root);
 group("Voice testing & preview",[["studio-local-mic","Check microphone and speaker locally."],["studio-common-test","Verify saved agent voice playback."],["studio-turn","Test a consent-based AI conversation."],["studio-gui-check","Check local installation and browser controls."],["studio-speech-lab","Review speech and audio testing tools."]]);
 group("Messaging & AI connection",[["chat-channels","Configure and test supported messaging channels."],["ai-chat-test","Verify the selected AI chat connection."]]);
 group("Usage & cost review",[["test-usage-meter","Review observed usage."],["cost-scenario","Calculate an illustrative cost estimate."]]);
 group("Provider connection setup",[["provider-new-section","Select country and provider, then continue."],["provider-form","Enter provider connection and routing details.","Connection details"],["twilio-account-panel","Store and verify the authorized Twilio account.","Twilio account"],["common-account-panel","Configure the selected provider account.","Account configuration"],["connection-credential-panel","Review protected credentials and read-only account checks.","Credential verification"]]);
 // Save and Close controls remain outside the section group.
}
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init,{once:true});else init();
})();
