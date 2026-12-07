(() => {
"use strict";
const id=x=>document.getElementById(x);
const make=(tag,cls,text)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(text!==undefined)n.textContent=text;return n;};
// Section counts are not readiness claims. Preserve original controls, IDs,
// visibility, handlers and all permission and safety checks.
function group(title,definitions,options={}){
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
   details.open=(options.expandAll||i===0)&&!panel.hidden;items.push({panel,details,marker,wasHidden:panel.hidden});
 });
 function visible(){
   const shown=items.filter(({panel})=>!panel.hidden);
   items.forEach(item=>{const {panel,details}=item;details.hidden=panel.hidden;if(options.expandAll&&item.wasHidden&&!panel.hidden)details.open=true;item.wasHidden=panel.hidden;details.classList.toggle("engage-last-step",shown.at(-1)?.details===details);});
   shown.forEach(({marker},i)=>marker.textContent=String(i+1));head.lastChild.textContent=shown.length+" sections";root.hidden=!shown.length;
 }
 const observer=new MutationObserver(visible);
 items.forEach(({panel,details})=>{observer.observe(panel,{attributes:true,attributeFilter:["hidden"]});if(!options.expandAll)details.addEventListener("toggle",()=>{if(details.open)for(const item of items)if(item.details!==details)item.details.open=false;});panel.addEventListener("invalid",()=>{details.open=true;},true);});
 visible();
}
function init(){
 group("Voice testing & preview",[["studio-local-mic","Check microphone and speaker locally."],["studio-common-test","Verify saved agent voice playback."],["studio-turn","Test a consent-based AI conversation."],["studio-gui-check","Check local installation and browser controls."],["studio-speech-lab","Review speech and audio testing tools."]]);
 group("Messaging & AI connection",[["chat-channels","Configure and test supported messaging channels."],["ai-chat-test","Verify the selected AI chat connection."]]);
 group("Usage & cost review",[["test-usage-meter","Review observed usage."],["cost-scenario","Calculate an illustrative cost estimate."]]);
 group("Provider connection setup",[["provider-form","Enter provider connection and routing details.","Connection details"],["twilio-account-panel","Store and verify the authorized Twilio account.","Twilio account"],["common-account-panel","Configure the selected provider account.","Account configuration"],["connection-credential-panel","Review protected credentials and read-only account checks.","Credential verification"]],{expandAll:true});
 // Save and Close controls remain outside the section group.
}
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init,{once:true});else init();
})();
