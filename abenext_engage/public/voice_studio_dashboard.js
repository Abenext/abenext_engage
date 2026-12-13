(() => {
"use strict";
const id=k=>document.getElementById(k),root=id("voice-studio"),flow=id("voice-workflow"),agent=id("studio-agent");
if(!root||!flow||!agent)return;
function init(){
 const make=(tag,cls,txt)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(txt!==undefined)e.textContent=txt;return e;};
 const button=(label,fn,cls="vs-note")=>{const b=make("button",cls,label);b.type="button";b.addEventListener("click",fn);return b;};
 const revision=document.querySelector('meta[name="engage-asset-revision"]')?.content||"unverified";
 const base="engage.voice.studio.v3:"+location.pathname+":";
 const read=k=>{try{return JSON.parse(localStorage.getItem(base+k)||"null");}catch(_){return null;}};
 const write=(k,v)=>{try{localStorage.setItem(base+k,JSON.stringify(v));}catch(_){}};
 const scope=()=>revision+":"+agent.value+":"+(agent.selectedOptions[0]?.dataset.modified||"");
 const storageKey=key=>["mic","gui"].includes(key)?key+":"+revision:key+":"+scope();
 const history=key=>{const x=read(storageKey(key));return x?.state==="success"||x?.state==="error"?x:null;};
 const record=(key,state)=>{if(state==="success"||state==="error")write(storageKey(key),{state,at:new Date().toISOString()});};
 const notes=make("dialog","vs-notes-dialog");notes.id="voice-studio-notes";
 const noteHead=make("header","vs-notes-head"),noteTitle=make("h3",null,"Notes"),noteBody=make("div","vs-notes-body");
 const close=button("×",()=>notes.close());close.setAttribute("aria-label","Close notes");noteHead.append(noteTitle,close);
 notes.append(noteHead,noteBody);root.append(notes);
 function showNotes(title,texts){noteTitle.textContent=title;noteBody.replaceChildren();for(const t of texts){if(!t)continue;noteBody.append(make("p",null,t));}if(!noteBody.childNodes.length)noteBody.append(make("p",null,"No additional details."));if(!notes.open)notes.showModal();}
 const staticNotes=[];
 function collect(container,heading){
   if(!container)return;
   const list=[];
   for(const p of container.querySelectorAll("p.studio-help:not([id])")){
      if(p.querySelector("a,button,input"))continue;
      const t=p.textContent.trim();if(!t)continue;list.push(t);p.classList.add("vs-note-source");
   }
   if(list.length){staticNotes.push(...list);const target=container.querySelector(".engage-process-body")||container;target.prepend(button("Notes",()=>showNotes(heading,list)));}
 }
 // Keep all existing consent controls and request handlers. Full disclosure remains accessible.
 collect(id("voice-step-agent"),"AI Agent — Notes");
 collect(id("voice-step-mic"),"Microphone & Speaker — Notes");
 collect(id("voice-step-preview"),"AI Conversation — Notes");
 collect(id("live-step-2"),"Call Policy — Notes");
 collect(id("live-step-4"),"Call Test — Notes");
 const consent=id("turn-consent");
 if(consent?.parentElement?.tagName==="LABEL"){
   const label=consent.parentElement,full=label.textContent.trim();staticNotes.push(full);
   for(const n of Array.from(label.childNodes))if(n!==consent)n.remove();
   label.append(document.createTextNode(" Allow microphone audio and agent instructions to be sent to the selected provider; charges may apply. Use non-customer data."));label.after(button("Notes",()=>showNotes("AI provider consent",[full])));
 }
 const context=id("turn-context-consent");
 if(context){const span=context.parentElement.querySelector("span");if(span){const full=span.textContent;staticNotes.push(full);span.textContent="Allow reviewed knowledge and prior conversation context to be sent to the AI provider. Use non-customer data.";context.parentElement.after(button("Notes",()=>showNotes("Conversation context",[full])));}}
 const remember=id("turn-remember");if(remember){const span=remember.parentElement.querySelector("span");if(span)span.textContent="Remember the last two conversation turns.";}
 const liveHelp=root.querySelector(":scope > .engage-live-control-card + p.studio-help");
 if(liveHelp){staticNotes.push(liveHelp.textContent.trim());liveHelp.classList.add("vs-note-source");}
 const header=root.querySelector(":scope > .studio-heading");
 header?.append(button("▤ Notes",()=>showNotes("Voice Studio — Notes",Array.from(new Set(staticNotes)))));
 const diag=id("studio-diagnostics"),diagDetails=id("studio-diagnostics-details"),diagCard=diag?.querySelector(".engage-diagnostics-card");
 if(!diagDetails||!diagCard)return;
 diag.hidden=false;diag.style.removeProperty("display");diagDetails.open=true;
 for(const el of diag.querySelectorAll("[data-studio-technical]"))el.hidden=false;
 diagDetails.querySelector(":scope > summary")?.classList.add("vs-note-source");
 diagCard.querySelector(":scope > a")?.classList.add("vs-note-source");
 const list=make("div","vs-diagnostics-list");diagDetails.append(list);
 const rows=[];
 function row(n,title,description,symbol,actions,body,detailsFn){
   const article=make("article","vs-diagnostic-row"),head=make("div","vs-diagnostic-head"),num=make("span","vs-number",String(n)),icon=make("span","vs-icon",symbol),copy=make("div","vs-diag-copy"),tools=make("div","vs-diag-actions"),right=make("div","vs-diag-right"),status=make("span","vs-badge","Not run");
   copy.append(make("strong",null,title),make("small",null,description));tools.append(...actions.filter(Boolean));right.append(status);
   if(detailsFn)right.append(button("Notes",()=>showNotes(title+" — Notes",detailsFn())));
   const actionsLine=make("div","vs-diag-action-line");actionsLine.append(tools,right);head.append(num,icon,copy,actionsLine);article.append(head);
   if(body){body.classList.add("vs-diag-body");article.append(body);}
   list.append(article);rows.push({article,status});return article;
 }
 const txt=(...els)=>els.filter(Boolean).flatMap(x=>x.children.length&&Array.from(x.children).every(c=>c.tagName==="P")?Array.from(x.children,c=>c.textContent.trim()):[x.textContent.trim()]).filter(Boolean);
 const common=id("studio-common-test"),commonRun=id("common-voice-run"),commonConsent=id("common-voice-consent"),commonAudio=id("common-voice-audio");
 const commonNote=common.querySelector("p.studio-help:not([id])"),commonLabel=commonConsent.closest("label");
 const voiceBody=make("div","vs-voice-consent");
 if(commonLabel){voiceBody.append(commonLabel);for(const n of Array.from(commonLabel.childNodes))if(n!==commonConsent)n.remove();commonLabel.append(document.createTextNode(" Authorize voice check and provider charges."));}
 if(commonAudio)voiceBody.append(commonAudio);
 row(6,"AI Voice Check","Verify the agent's voice with a short sample.","♫",[commonRun,id("common-voice-stop"),id("common-voice-replay")],voiceBody,()=>txt(commonNote,id("common-voice-status")));
 const media=id("turn-rtp-test"),mediaParent=media.parentElement;
 row(7,"Telephone Media Check","Check local telephone media and signaling.","☎",[media],null,()=>txt(id("turn-rtp-status"),id("turn-route-status"),id("turn-health-status")));
 const gui=id("studio-gui-check"),guiRun=id("gui-check-run");
 row(8,"Browser & Server Checks","Verify browser controls, assets and server services.","▣",[guiRun],null,()=>txt(gui.querySelector("p.studio-help:not([id])"),id("gui-check-status"),id("gui-check-results")));
 const setup=id("live-step-1"),setupButton=id("live-phone-check");
 row(9,"Live Setup Check","Validate the saved voice provider and AI agent route.","⇄",[setupButton],null,()=>txt(id("live-phone-status"),id("live-phone-results")));
 const runtime=id("live-step-3"),renewal=id("live-renewal-panel"),refresh=id("live-renewal-refresh"),runtimeBody=make("div","vs-runtime-body");
 runtimeBody.hidden=true;runtimeBody.append(renewal,id("live-phone-results"));
 const runtimeToggle=button("Details",()=>{runtimeBody.hidden=!runtimeBody.hidden;runtimeToggle.setAttribute("aria-expanded",String(!runtimeBody.hidden));});runtimeToggle.setAttribute("aria-expanded","false");
 row(10,"Runtime Status","Review media service and current live authorization.","▤",[refresh,runtimeToggle],runtimeBody,()=>txt(id("live-renewal-message"),id("live-renewal-scope")));
 const lab=id("studio-speech-lab");
 row(11,"Speech-to-Speech Lab","Isolated operator voice environment.","≋",[],null,()=>txt(lab));
 // Retain source status elements in the DOM for existing JS, but present details only on demand.
 for(const el of [common,mediaParent,id("turn-route-status"),id("turn-rtp-status"),id("turn-health-status"),gui,setup,runtime,lab])el?.classList.add("vs-diagnostic-source");
 // Existing live_phone.js requires its original step markers and state labels; only visibility changes.
 const progress=make("nav","vs-progress");progress.setAttribute("aria-label","Voice Studio progress");
 const stages=[
   {name:"AI Agent",panel:"voice-step-agent"},
   {name:"Microphone",panel:"voice-step-mic"},
   {name:"AI Conversation",panel:"voice-step-preview"},
   {name:"Call Policy",panel:"live-step-2"},
   {name:"Call Test",panel:"live-step-4"},
   ...["AI Voice","Media Check","Browser & Server","Live Setup","Runtime","Speech Lab"].map((name,i)=>({name,row:rows[i]}))
 ];
 progress.style.setProperty("--vs-step-count",String(stages.length));
 let active=-1;
 function select(index,scroll=false){
   active=index;write("active-v5",index);
   stages.forEach((stage,i)=>{
     stage.button.setAttribute("aria-current",i===index?"step":"false");
     if(stage.panel){
       const el=id(stage.panel);
       el.classList.remove("vs-panel-hidden");
       if(el.open!==(i===index))el.open=i===index;
     }else{
       stage.row.article.classList.toggle("vs-selected",i===index);
     }
   });
   runtimeBody.hidden=index!==9;
   runtimeToggle.setAttribute("aria-expanded",String(index===9));
   const stage=stages[index];
   if(scroll)(stage.panel?id(stage.panel):stage.row.article).scrollIntoView({block:"nearest",behavior:"smooth"});
   paint();
 }
 for(const [i,stage] of stages.entries()){
   const b=button("",()=>select(i,true),"vs-progress-step"),marker=make("span","vs-progress-marker",String(i+1));
   b.append(marker,make("span","vs-progress-name",stage.name));stage.button=b;stage.marker=marker;progress.append(b);
   if(stage.panel){
     const panel=id(stage.panel);
     panel.addEventListener("toggle",()=>{
       if(panel.open&&active!==i)select(i);
       else if(!panel.open&&active===i){
         active=-1;b.setAttribute("aria-current","false");paint();
       }
     });
   }else{
     const head=stage.row.article.querySelector(".vs-diag-copy");
     const target=button(stage.name,()=>select(i,true),"vs-diag-select");
     target.textContent=head.querySelector("strong").textContent;
     head.querySelector("strong").replaceChildren(target);
   }
 }
 runtimeToggle.addEventListener("click",()=>{if(!runtimeBody.hidden)select(9);else if(active===9){active=-1;stages[9].button.setAttribute("aria-current","false");rows[4].article.classList.remove("vs-selected");paint();}});
 flow.before(progress);
 const track=[["mic","mic-start"],["conversation","turn-stop"],["voice","common-voice-run"],["media","turn-rtp-test"],["gui","gui-check-run"]];
 function outcome(key,el){const live=el?.dataset.testState;if(live==="working")return {state:"working",last:false};if(live==="success"||live==="error")return {state:live,last:false};const old=history(key);return old?{state:old.state,last:true,at:old.at}:{state:"pending",last:false};}
 function setBadge(index,state,label){const r=rows[index];r.article.dataset.state=state;r.status.textContent=label;}
 function paint(){
   const m=outcome("mic",id("mic-start")),v=outcome("conversation",id("turn-stop"));
   const policy=id("live-step-2")?.dataset.state==="done",route=setup.dataset.state==="done",runtimeReady=id("live-renewal-state").textContent==="Authorized · Online"&&runtime.dataset.state==="done";
   const voiceDone=m.state==="success"&&v.state==="success";
   const callDone=false; // No existing successful end-to-end call acceptance event is emitted.
   const values=[!!agent.value,m.state==="success",v.state==="success",policy,callDone,outcome("voice",commonRun).state==="success",outcome("media",media).state==="success",outcome("gui",guiRun).state==="success",route,runtimeReady,false];
   stages.forEach((stage,i)=>{const complete=values[i];stage.button.dataset.state=complete?"done":i===active?"current":"pending";stage.marker.textContent=String(i+1);stage.button.title=((i===1&&m.state==="success"&&m.last)||(i===2&&v.state==="success"&&v.last))?"Voice checks last passed in this browser; retest if settings or device changed.":stage.name;});
   const names=[["voice",commonRun],["media",media],["gui",guiRun]];
   names.forEach(([key,el],i)=>{const o=outcome(key,el);setBadge(i,o.state,o.state==="success"?(o.last?"Last passed":"Passed"):o.state==="error"?(o.last?"Last failed":"Failed"):o.state==="working"?"Checking…":"Not run");if(o.at)rows[i].status.title="Last check: "+new Date(o.at).toLocaleString();else rows[i].status.removeAttribute("title");});
   const routeState=setup.dataset.state;setBadge(3,route?"success":routeState==="error"?"error":routeState==="running"?"working":"pending",route?"Route checked":routeState==="error"?"Review":routeState==="running"?"Checking…":"Pending");
   const runtimeState=id("live-renewal-state").textContent;setBadge(4,runtimeReady?"success":runtimeState==="Checking"?"working":"pending",runtimeReady?"Authorized":runtimeState||"Pending");
   setBadge(5,"pending","Operator only");
   for(const [step,o] of [[id("voice-step-mic"),m],[id("voice-step-preview"),v]])if(o.last&&o.state==="success"&&step.dataset.state!=="done"){step.dataset.state="done";const label=id(step.id+"-state");if(label)label.textContent="Last passed";}
 }
 for(const [key,buttonId] of track){const el=id(buttonId);new MutationObserver(()=>{record(key,el.dataset.testState);paint();}).observe(el,{attributes:true,attributeFilter:["data-test-state"]});}
 for(const el of [id("live-step-2"),setup,runtime])new MutationObserver(paint).observe(el,{attributes:true,attributeFilter:["data-state"]});
 new MutationObserver(paint).observe(id("live-renewal-state"),{childList:true,subtree:true,characterData:true});
 agent.addEventListener("change",()=>{if(agent.value)write("agent",agent.value);paint();});
 function restoreAgent(){if(agent.value)return;const last=read("agent");if(typeof last==="string"&&Array.from(agent.options).some(o=>o.value===last)){agent.value=last;agent.dispatchEvent(new Event("change"));}}
 new MutationObserver(()=>{restoreAgent();paint();}).observe(agent,{childList:true});
 restoreAgent();const savedStage=read("active-v5");select(Number.isInteger(savedStage)&&savedStage>=0&&savedStage<stages.length?savedStage:0);paint();
}
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init,{once:true});else init();
})();