(() => {
"use strict";
const id=x=>document.getElementById(x);
const make=(tag,cls,text)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(text!==undefined)n.textContent=text;return n;};
// Section counts are not readiness claims. Preserve original controls, IDs,
// visibility, handlers and all permission and safety checks.
let sequence=0;
function nameForStep(step){return step.querySelector("summary .engage-process-copy strong")?.textContent.trim()||"Setup";}
function attachProgress(root,steps,openOnly){
 if(root.id==="voice-workflow"||steps.length<2||root.dataset.horizontalProgress)return;
 root.dataset.horizontalProgress="1";
 const nav=make("nav","engage-horizontal-progress");
 nav.setAttribute("aria-label","Setup progress");
 const head=root.querySelector(":scope > .engage-process-heading");
 if(head)head.after(nav);else root.prepend(nav);
 const entries=steps.map(step=>{
   const b=make("button","engage-horizontal-step"),circle=make("span","engage-horizontal-circle"),name=make("span","engage-horizontal-name");
   b.type="button";name.textContent=step.querySelector("summary .engage-process-copy strong")?.textContent.trim()||"Setup";
   b.append(circle,name);b.addEventListener("click",()=>{if(!step.hidden){openOnly(step);refresh();}});
   nav.append(b);return {step,b,circle};
 });
 function refresh(){
   const shown=entries.filter(x=>!x.step.hidden);
   nav.hidden=shown.length<2;
   let active=shown.find(x=>x.step.open);
   if(!active&&shown.length){active=shown.find(x=>x.step.dataset.state!=="done")||shown[0];}
   entries.forEach(({step,b,circle})=>{
     const visible=!step.hidden,i=shown.findIndex(x=>x.step===step),current=active?.step===step;
     b.hidden=!visible;
     const state=step.dataset.state||"pending";
     b.dataset.state=state==="done"?"done":state==="error"?"error":state==="running"?"running":current?"current":"pending";
     b.setAttribute("aria-current",current?"step":"false");
     circle.textContent=String(i+1);
     b.setAttribute("aria-label",nameForStep(step)+": "+(state==="done"?"Completed":state==="error"?"Check failed":state==="running"?"Processing":current?"Current step":"Pending"));
     b.classList.toggle("engage-horizontal-last",i===shown.length-1);
     // Keep every applicable step heading visible; native details controls its body.
   });
 }
 const observer=new MutationObserver(refresh);
 steps.forEach(step=>observer.observe(step,{attributes:true,attributeFilter:["hidden","open","data-state"]}));
 refresh();
}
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
 attachProgress(root,steps,openOnly);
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
     marker.textContent=String(i+1);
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
// One local-only visibility control for every credential input in the workspace.
// Never fetch saved credentials, copy values into markup, or change validation.
function bindCredentialVisibility(){
 const controls=[];
 for(const field of document.querySelectorAll('input[type="password"]')){
   if(field.dataset.engageVisibility)continue;
   const wrap=make("span","engage-secret-field"),button=make("button","engage-secret-toggle");
   button.type="button";
   const label=field.labels?.[0]?.textContent.trim()||"credential";
   field.before(wrap);wrap.append(field,button);
   field.dataset.engageVisibility="1";
   if(field.id)button.setAttribute("aria-controls",field.id);
   function render(show){
     field.type=show?"text":"password";
     button.setAttribute("aria-pressed",String(show));
     button.setAttribute("aria-label",(show?"Hide ":"Show ")+label);
     button.title=(show?"Hide ":"Show ")+label;
     field.dispatchEvent(new CustomEvent("engage-credential-visibility",{detail:{visible:show}}));
     button.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7-10-7-10-7Z"/><circle cx="12" cy="12" r="3"/>'+(show?'<path d="m3 3 18 18"/>':'')+'</svg>';
   }
   function hide(){if(field.type!=="password")render(false);}
   function sync(){
     const disabled=field.matches(":disabled");
     if(disabled||!field.value)hide();
     if(button.disabled!==disabled)button.disabled=disabled;
   }
   render(false);sync();
   button.addEventListener("click",()=>{if(!field.matches(":disabled"))render(field.type==="password");});
   field.addEventListener("input",()=>{if(!field.value)hide();});
   wrap.addEventListener("focusout",e=>{if(!wrap.contains(e.relatedTarget))hide();});
   field.form?.addEventListener("submit",hide,true);
   field.form?.addEventListener("reset",hide,true);
   new MutationObserver(sync).observe(field,{attributes:true,attributeFilter:["disabled"]});
   controls.push(hide);
 }
 document.addEventListener("visibilitychange",()=>{if(document.hidden)controls.forEach(hide=>hide());});
}
function init(){
 bindCredentialVisibility();
 alignRecordActions();
 for(const root of document.querySelectorAll(".engage-process"))bindAccordion(root);
 if(id("voice-workflow")&&id("studio-agent")){
   const root=id("voice-workflow"),agent=id("studio-agent");
   const syncAgent=()=>{const step=id("voice-step-agent"),selected=!!agent.value;step.dataset.state=selected?"done":"pending";id("voice-step-agent-state").textContent=selected?"Selected":"Select agent";};
   agent.addEventListener("change",syncAgent);syncAgent();
   for(const [stepId,buttonId,success] of [["voice-step-mic","mic-start","Recording ready"],["voice-step-preview","turn-stop","Response received"]]){
     const step=id(stepId),button=id(buttonId),label=id(stepId+"-state");
     const sync=()=>{const state=button.dataset.testState;step.dataset.state=state==="success"?"done":state==="working"?"running":state==="error"?"error":"pending";label.textContent=state==="success"?success:state==="working"?"Processing…":state==="error"?"Check result":"Not tested";};
     new MutationObserver(sync).observe(button,{attributes:true,attributeFilter:["data-test-state"]});sync();
   }
   // The ordinary workflow never exposes the technical panels.
   if(new URLSearchParams(location.search).get("diagnostics")==="1"){
     const panel=id("studio-diagnostics"),details=id("studio-diagnostics-details");
     panel.hidden=false;panel.style.removeProperty("display");
     for(const el of panel.querySelectorAll("[data-studio-technical]"))el.hidden=false;
     if(location.hash==="#live-license-panel"){location.replace("/engage_licensing#live-license-panel");}
   }
 }

 group("Messaging & AI connection",[["chat-channels","Configure and test supported messaging channels."],["ai-chat-test","Verify the selected AI chat connection."]]);
 group("Usage & cost review",[["test-usage-meter","Review observed usage."],["cost-scenario","Calculate an illustrative cost estimate."]]);
 group("Provider connection setup",[["provider-new-section","Select country and provider, then continue."],["provider-form","Enter provider connection and routing details.","Connection details"],["twilio-account-panel","Store and verify the authorized Twilio account.","Twilio account"],["common-account-panel","Configure the selected provider account.","Account configuration"],["connection-credential-panel","Review protected credentials and read-only account checks.","Credential verification"]]);
 // Save and Close controls remain outside the section group.
}
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init,{once:true});else init();
})();
