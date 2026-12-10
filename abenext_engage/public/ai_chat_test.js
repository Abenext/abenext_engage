(() => {
"use strict";
const id=k=>document.getElementById(k),form=id("ai-chat-form");
if(!form)return;
const csrf=document.querySelector('meta[name="engage-csrf"]')?.content,button=id("ai-chat-send"),session=id("ai-chat-session"),consent=id("ai-chat-consent"),agent=id("ai-chat-agent"),language=id("ai-chat-language");
let ready=false,busy=false,isolatedReady=false,availableAgents=[],availableSources=[],finished=false,pendingSetup=null;
function selected(){return availableAgents.find(a=>a.name===agent.value);}
function sync(){button.disabled=!ready||busy||finished||!csrf||!consent.checked;agent.disabled=busy;language.disabled=busy||!!selected();}
function newSession(){const bytes=crypto.getRandomValues(new Uint8Array(16));session.value="TEST-AI-"+Array.from(bytes,x=>x.toString(16).padStart(2,"0")).join("");finished=false;}
async function api(method,payload){
 const opts={credentials:"same-origin",cache:"no-store",headers:{"Accept":"application/json"}};
 if(payload){opts.method="POST";opts.headers["Content-Type"]="application/json";opts.headers["X-Frappe-CSRF-Token"]=csrf;opts.body=JSON.stringify(payload);}
 const response=await fetch("/api/method/abenext_engage.chat_test_api."+method,opts),data=await response.json();
 if(!response.ok||data.exc||data.exception||!("message" in data))throw Error("Unavailable");
 return data.message;
}
function applySetup(data){pendingSetup=data||null;if(!data)return;if(Array.from(agent.options).some(o=>o.value===data.ai_agent))agent.value=data.ai_agent;choose();const source=id("ai-chat-source");if(Array.from(source.options).some(o=>o.value===data.knowledge_source))source.value=data.knowledge_source;if(data.language)language.value=data.language;newSession();consent.checked=false;sync();}\nwindow.addEventListener("engage-chat-setup",e=>applySetup(e.detail));\nfunction choose(){
 const a=selected();if(a)language.value=a.language;
 const source=id("ai-chat-source");source.replaceChildren(new Option("Select knowledge or public question",""));
 if(a?.ai_provider==="Google Gemini"){source.add(new Option("General AI knowledge","__general__"));source.add(new Option("Public internet search","__web__"));}
 availableSources.forEach(r=>source.add(new Option(r.title+" — "+r.language,r.name)));
 ready=!!a||(!agent.value&&isolatedReady);newSession();consent.checked=false;
 id("ai-chat-capability").textContent=a?a.agent_name+" · "+a.ai_provider+" · Site-authorized AI response":isolatedReady?"One isolated AI request armed":"Operator authorization or key required";sync();
}
api("capability").then(data=>{
 if(!data.enabled){id("ai-chat-capability").textContent="AI generation locked on this site";return;}
 isolatedReady=data.ready===true;availableAgents=Array.isArray(data.agents)?data.agents:[];
 agent.replaceChildren();
 if(data.isolated)agent.add(new Option("Authorized AI connection",""));
 availableAgents.forEach(a=>agent.add(new Option(a.agent_name+" — "+a.ai_provider,a.name)));
 if(!agent.options.length)return;
 availableSources=Array.isArray(data.sources)?data.sources:[];
 form.hidden=false;choose();if(pendingSetup)applySetup(pendingSetup);

}).catch(()=>{id("ai-chat-capability").textContent="AI capability unavailable.";}).finally(sync);
agent.addEventListener("change",choose);
id("ai-chat-new").addEventListener("click",()=>{if(!busy){newSession();consent.checked=false;sync();}});
id("ai-chat-source").addEventListener("change",()=>{if(!busy){newSession();consent.checked=false;sync();}});
form.addEventListener("change",sync);
form.addEventListener("submit",async e=>{
 e.preventDefault();if(button.disabled||!form.reportValidity())return;
 const a=selected();busy=true;button.setAttribute("aria-busy","true");if(!a)ready=false;sync();id("ai-chat-status").textContent="Running one authorized AI request…";
 const answer=id("ai-chat-answer");answer.hidden=true;answer.textContent="";
 const payload={session_label:session.value,source_id:id("ai-chat-source").value,language:language.value,question:id("ai-chat-question").value,confirmation:a?"AUTHORIZE_SELECTED_AGENT_CHAT":"AUTHORIZED_FICTIONAL_AI_CHAT"};
 try{
   const result=await api(a?"ask_selected":"ask",a?{...payload,agent:a.name}:payload);
   if(!result.verified){id("ai-chat-status").textContent=result.reason||"Unconfirmed";return;}
   const exchange=result.exchange;answer.textContent=exchange.answer;answer.hidden=false;finished=exchange.turn_number>=3;
   id("ai-chat-status").textContent="Turn "+exchange.turn_number+" / 3 · "+exchange.source_title+" · AI answer unverified. "+(a?(finished?"Start a new conversation.":"Site cooldown applies before the next authorized turn."):"Copy this conversation label to continue after operator rearms and page reloads.");
 }catch(_){id("ai-chat-status").textContent="Result not confirmed. Check history and charges before retrying.";}
 finally{button.removeAttribute("aria-busy");busy=false;consent.checked=false;sync();}
});
})();