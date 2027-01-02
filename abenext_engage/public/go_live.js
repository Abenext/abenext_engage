(() => {
"use strict";
// Last step of Voice Studio: what is missing, one button for on and off.
const id=k=>document.getElementById(k),agent=id("studio-agent"),panel=id("go-live"),step=id("live-step-4");
if(!agent||!panel)return;
const csrf=document.querySelector('meta[name="engage-csrf"]')?.content;
const title=id("go-live-title"),note=id("go-live-note"),needs=id("go-live-needs"),accept=id("go-live-accept"),acceptRow=id("go-live-accept-row"),on=id("go-live-on"),off=id("go-live-off"),incoming=id("go-live-incoming"),call=id("go-live-call"),problem=id("studio-agent-need"),label=id("live-step-4-state");
const calls=id("follow-up-calls"),again=id("follow-up-unanswered"),followBox=id("follow-up-settings"),from=id("follow-up-start"),to=id("follow-up-end"),auto=id("follow-up-auto"),outgoing=id("live-phone-outgoing");
for(const [el,a,b] of [[from,7,20],[to,8,21]])for(let h=a;h<=b;h++)el.add(new Option(String(h).padStart(2,"0")+":00",h));
let followDirty=false;
function showAuto(){id("follow-up-auto-row").hidden=!calls.checked;id("follow-up-auto-note").hidden=auto.value!=="auto";}
const fitted=new Set();
let carry="";
let state=null,busy=false,run=0,timer=0;
async function api(method,data,post=false){
 let url="/api/method/abenext_engage.go_live_api."+method;
 const opts={credentials:"same-origin",cache:"no-store",redirect:"error",signal:AbortSignal.timeout(30000),headers:{Accept:"application/json"}};
 if(post){opts.method="POST";opts.headers["Content-Type"]="application/json";opts.headers["X-Frappe-CSRF-Token"]=csrf;opts.body=JSON.stringify(data);}
 else url+="?"+new URLSearchParams(data);
 const r=await fetch(url,opts),d=await r.json();
 if(!r.ok||d.exc||!d.message)throw Error("Not confirmed");
 return d.message;
}
function line(item,box){box.append(item.text);if(item.url){const a=document.createElement("a");a.href=item.url;a.className="manual-link";a.textContent="Open";box.append(" ",a);}}
function paint(message){
 const d=state,live=d?.on===true;
 title.textContent=!agent.value?"Choose an agent first":!d?"Checking…":live?"Calling is on":d.starting?"Calling is starting…":"Calling is off";
 title.dataset.tone=live?"success":"warning";
 note.textContent=message||(d?.changed?"Settings changed since calling was turned on, so it was switched off. Turn it on again to use the new settings.":live?"This agent can use the phone now.":d&&!d.needs.length&&!d.starting?"Everything is ready.":"");
 needs.replaceChildren();needs.hidden=!d?.needs.length;
 for(const item of d?.needs||[]){const li=document.createElement("li");line(item,li);needs.append(li);}
 problem.replaceChildren();problem.hidden=!d?.agent_need;if(d?.agent_need)line(d.agent_need,problem);
 const ready=!!d&&!d.on&&!d.starting&&!d.needs.length&&!!d.digest;
 acceptRow.hidden=on.hidden=!ready;on.disabled=busy||!csrf||!accept.checked;accept.disabled=busy;
 off.hidden=!(d?.on||d?.starting);off.disabled=busy||!csrf;
 const heard=id("go-live-heard");heard.replaceChildren();heard.hidden=!d?.digest;
 if(d?.digest){
  heard.append("Callers hear: "+(d.company||"no company name yet")+" · voice "+d.voice+". ");
  for(const [text,url] of [[d.company?"Change name":"Add company name","/engage_settings"],["Change voice","/engage_ai_settings"]]){const a=document.createElement("a");a.href=url;a.className="manual-link";a.textContent=text;heard.append(a," ");}
 }
 incoming.hidden=!d?.incoming_url;id("go-live-incoming-url").textContent=d?.incoming_url||"";
 call.hidden=!(live&&d.outgoing);
 const last=id("go-live-problem");last.hidden=!d?.problem;last.textContent=d?.problem?"Last call: "+d.problem:"";
 step.dataset.state=live?"done":"pending";label.textContent=live?"On":d?.starting?"Starting":"Off";
 if(d?.followups&&!followDirty){calls.checked=d.followups.calls;again.value=d.followups.unanswered;from.value=d.followups.start;to.value=d.followups.end;auto.value=d.followups.auto?"auto":"ask";}
 showAuto();
 opening.paint(d?.opening);
 followBox.hidden=!outgoing.checked;
 const badge=id("engage-site-status");if(badge&&d&&/^Live calling/.test(badge.textContent.trim()))badge.lastChild.textContent=live?"Live calling on":"Live calling off";
 const first=id("voice-step-agent");
 if(agent.value&&d){first.dataset.state=d.agent_need?"error":"done";id("voice-step-agent-state").textContent=d.agent_need?"Needs attention":"Ready";}
}
// Welcome message, menu and Knowledge Base, saved with the call settings.
const opening=(()=>{
 const box=id("opening-menu"),into=id("opening-incoming"),out=id("opening-outgoing"),know=id("opening-knowledge"),add=id("opening-add"),incomingOn=id("live-phone-incoming");
 let dirty=false,before="";
 const show=()=>{id("opening-incoming-field").hidden=id("opening-menu-field").hidden=!incomingOn.checked;id("opening-outgoing-field").hidden=!outgoing.checked;add.hidden=box.children.length>=6;};
 const touch=()=>{dirty=true;show();};
 function row(data){
  const r=document.createElement("div");r.className="opening-row";
  const key=document.createElement("select"),label=document.createElement("input"),what=document.createElement("input"),drop=document.createElement("button");
  key.setAttribute("aria-label","Key");for(let i=1;i<10;i++)key.add(new Option("Press "+i,String(i)));key.value=data.digit;
  label.type=what.type="text";label.maxLength=40;what.maxLength=300;label.placeholder="Sales";what.placeholder="What the AI should do, for example: explain packages and note the need";
  label.setAttribute("aria-label","Option name");what.setAttribute("aria-label","What the AI should do");label.value=data.label||"";what.value=data.note||"";
  drop.type="button";drop.className="opening-remove";drop.textContent="Remove";drop.addEventListener("click",()=>{r.remove();touch();});
  r.append(key,label,what,drop);return r;
 }
 const values=()=>({incoming:into.value,outgoing:out.value,menu:[...box.children].map(r=>{const [k,l,w]=r.querySelectorAll("select,input");return {digit:k.value,label:l.value,note:w.value};})});
 add.addEventListener("click",()=>{const used=new Set(values().menu.map(x=>x.digit));let n=1;while(used.has(String(n)))n++;const r=row({digit:String(n)});box.append(r);touch();r.querySelector("input").focus();});
 for(const el of [into,out,know,box])el.addEventListener("input",()=>{dirty=true;});
 for(const el of [incomingOn,outgoing])el.addEventListener("change",show);
 return {
  paint(d){
   if(d&&!dirty){into.value=d.incoming;out.value=d.outgoing;box.replaceChildren(...d.menu.map(row));know.checked=d.knowledge;before=JSON.stringify([values(),know.checked]);}
   if(d)id("opening-knowledge-count").textContent="("+d.knowledge_ready+" ready)";
   const heard=d?.heard?.[incomingOn.checked?"incoming":"outgoing"]||"";
   id("opening-heard").hidden=!heard;id("opening-heard-text").textContent=heard;id("opening-heard-text").dir=/[\u0600-\u06ff]/.test(heard)?"auto":"ltr";
   show();
  },
  async save(){
   if(JSON.stringify([values(),know.checked])===before){dirty=false;return;}
   const d=await api("save_opening",{agent:agent.value,values:values(),knowledge:know.checked},true);
   if(d.saved!==true){const e=Error(d.reason||"Not saved");e.shown=true;throw e;}
   dirty=false;
  },
  reset(){dirty=false;}
 };
})();
async function load(message){
 const n=++run;clearTimeout(timer);
 if(!agent.value){state=null;paint();return;}
 try{let d=await api("status",{agent:agent.value});if(n!==run)return;const was=state?.on;
  if(!d.stale)fitted.delete(agent.value);
  if(d.stale&&csrf&&!fitted.has(agent.value)){
   // The agent changed after the call settings were saved: keep the settings, ask to turn on again.
   fitted.add(agent.value);
   try{d=await api("refresh",{agent:agent.value},true);if(n!==run)return;if(d.done){carry="The agent was changed. Your call settings are kept. Turn calling on again.";agent.dispatchEvent(new Event("change",{bubbles:true}));return;}}
   catch(_){if(n!==run)return;}
  }
  state=d;if(d.on)carry="";paint(message||carry);if(d.on&&!was)window.dispatchEvent(new Event("engage-live-authorization-refreshed"));}
 catch(_){if(n===run){state=null;paint("Status unavailable. Reload the page.");}}
 if(n===run&&state?.starting)timer=setTimeout(()=>load(),3000);
}
async function act(method,data,failed){
 busy=true;paint("Please wait…");const n=++run;
 try{const d=await api(method,data,true);if(n!==run)return;state=d;accept.checked=false;busy=false;paint(d.done?"":failed);window.dispatchEvent(new Event("engage-live-authorization-refreshed"));if(d.starting)timer=setTimeout(()=>load(),3000);}
 catch(_){busy=false;load("Not confirmed. Check the status before trying again.");}
 finally{busy=false;}
}
accept.addEventListener("change",()=>paint());
on.addEventListener("click",()=>{if(!on.disabled&&state?.digest)act("turn_on",{agent:agent.value,digest:state.digest,accepted:accept.checked},"Calling was not turned on. Check the list and try again.");});
off.addEventListener("click",async()=>{if(!off.disabled&&await window.EngageNotice.confirm("Turn calling off? No new calls will start. End a call that is in progress first."))act("turn_off",{agent:agent.value},"Not confirmed.");});
agent.addEventListener("change",()=>{opening.reset();state=null;paint();load();});
window.addEventListener("engage-live-config-updated",()=>load());
id("live-operator-stop").addEventListener("click",()=>setTimeout(()=>load(),4000));
for(const el of [calls,again,from,to,auto])el.addEventListener("change",()=>{followDirty=true;showAuto();});
outgoing.addEventListener("change",()=>{followBox.hidden=!outgoing.checked;});
window.addEventListener("engage-live-config-updated",()=>{followBox.hidden=!outgoing.checked;});
// Saved together with the other call settings.
window.EngageFollowups={
 get calls(){return outgoing.checked&&calls.checked;},
 get auto(){return this.calls&&auto.value==="auto";},
 async save(){
  await opening.save();
  if(!state?.followups||(state.followups.calls===this.calls&&state.followups.auto===this.auto&&state.followups.unanswered===again.value&&state.followups.start===Number(from.value)&&state.followups.end===Number(to.value))){followDirty=false;return;}
  const d=await api("save_followups",{calls:this.calls,auto:this.auto,unanswered:again.value,start:Number(from.value),end:Number(to.value)},true);
  if(d.saved!==true){const e=Error(d.reason||"Not saved");e.shown=true;throw e;};
  followDirty=false;state.followups={calls:d.calls,auto:d.auto,unanswered:d.unanswered,start:d.start,end:d.end};
 }
};
// A call can end with a problem while this page is open.
setInterval(()=>{if(state?.on&&!busy&&!document.hidden)load();},15000);
paint();load();
})();
