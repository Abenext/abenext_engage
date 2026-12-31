(() => {
"use strict";
// Voice Studio step bar. The steps and their numbers come from the page itself,
// so the bar, the list and the order can never disagree.
const id=k=>document.getElementById(k),root=id("voice-studio"),flow=id("voice-workflow"),agent=id("studio-agent");
if(!root||!flow||!agent)return;
const NAMES=["Choose agent","Call settings","Turn on calling"];
function init(){
 const make=(tag,cls,txt)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(txt!==undefined)e.textContent=txt;return e;};
 const base="engage.voice.studio.v5:";
 const read=k=>{try{return JSON.parse(localStorage.getItem(base+k)||"null");}catch(_){return null;}};
 const write=(k,v)=>{try{localStorage.setItem(base+k,JSON.stringify(v));}catch(_){}};
 const steps=Array.from(flow.querySelectorAll(":scope > .engage-process-step"));
 const bar=make("nav","vs-progress");bar.setAttribute("aria-label","Voice Studio progress");
 bar.style.setProperty("--vs-step-count",String(steps.length));
 const buttons=steps.map((step,i)=>{
   step.querySelector(".engage-process-marker").textContent=String(i+1);
   const b=make("button","vs-progress-step");b.type="button";
   b.append(make("span","vs-progress-marker",String(i+1)),make("span","vs-progress-name",NAMES[i]||step.querySelector("strong").textContent));
   b.addEventListener("click",()=>{step.open=true;});
   bar.append(b);return b;
 });
 flow.before(bar);
 // Saving the call settings leads straight to the last step.
 window.addEventListener("engage-live-config-updated",()=>{if(id("live-step-2")?.open)steps[steps.length-1].open=true;});
 const show=step=>{step.open=true;};
 steps.forEach((step,i)=>{
   // The bar already lists every step, so the heading only names the open one.
   step.querySelector("summary").addEventListener("click",e=>e.preventDefault());
   step.querySelector("summary").tabIndex=-1;
   const nav=make("div","vs-step-nav");
   const go=(label,cls,to)=>{const b=make("button",cls,label);b.type="button";b.addEventListener("click",()=>{show(steps[to]);bar.scrollIntoView({block:"nearest"});});nav.append(b);};
   if(i>0)go("Back","studio-reset",i-1);
   if(i<steps.length-1&&step.id!=="live-step-2")go("Next: "+NAMES[i+1],"directory-open vs-next",i+1);
   step.querySelector(":scope > .engage-process-body").append(nav);
 });
 function paint(){
   // The first step that is not finished is the one to do next. Later steps
   // stay grey until then, even when their own check has already passed.
   const next=steps.findIndex(s=>s.dataset.state!=="done");
   steps.forEach((step,i)=>{
     const done=step.dataset.state==="done",b=buttons[i];
     b.dataset.state=done?"done":step.dataset.state==="error"?"error":i===next?"current":"pending";
     b.setAttribute("aria-current",step.open?"step":"false");
     b.title=step.querySelector("strong").textContent+(done?" — done":i===next?" — next":"");
   });
 }
 const observer=new MutationObserver(paint);
 steps.forEach(step=>{
   observer.observe(step,{attributes:true,attributeFilter:["data-state","open"]});
   step.addEventListener("toggle",()=>{if(step.open)write("step",step.id);});
 });
 agent.addEventListener("change",()=>{if(agent.value)write("agent",agent.value);paint();});
 function restoreAgent(){if(agent.value)return;const last=read("agent");if(typeof last==="string"&&Array.from(agent.options).some(o=>o.value===last)){agent.value=last;agent.dispatchEvent(new Event("change"));}}
 new MutationObserver(()=>{restoreAgent();paint();}).observe(agent,{childList:true});
 restoreAgent();
 const saved=id(read("step")||"");if(saved&&steps.includes(saved))saved.open=true;
 paint();
}
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init,{once:true});else init();
})();
