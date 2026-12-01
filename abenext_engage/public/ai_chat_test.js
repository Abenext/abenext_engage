(() => {
  "use strict";
  const id=k=>document.getElementById(k),form=id("ai-chat-form");
  if(!form)return;
  const csrf=document.querySelector('meta[name="engage-csrf"]')?.content,button=id("ai-chat-send"),session=id("ai-chat-session"),consent=id("ai-chat-consent");
  let ready=false,busy=false;
  function sync(){button.disabled=!ready||busy||!csrf||!consent.checked;}
  function newSession(){const bytes=crypto.getRandomValues(new Uint8Array(16));session.value="TEST-AI-"+Array.from(bytes,x=>x.toString(16).padStart(2,"0")).join("");}
  async function api(method,payload){
    const opts={credentials:"same-origin",cache:"no-store",headers:{"Accept":"application/json"}};
    if(payload){opts.method="POST";opts.headers["Content-Type"]="application/json";opts.headers["X-Frappe-CSRF-Token"]=csrf;opts.body=JSON.stringify(payload);}
    const response=await fetch("/api/method/abenext_engage.chat_test_api."+method,opts),data=await response.json();
    if(!response.ok||data.exc||data.exception||!("message" in data))throw Error("Unavailable");
    return data.message;
  }
  api("capability").then(data=>{
    id("ai-chat-capability").textContent=!data.enabled?"AI generation locked on this site":data.ready?"One AI request armed":"Operator authorization or key required";
    if(!data.enabled)return;
    const select=id("ai-chat-source");
    select.add(new Option("Select reviewed source",""));
    data.sources.forEach(r=>select.add(new Option(r.title+" — "+r.language,r.name)));
    newSession();form.hidden=false;ready=data.ready===true&&data.sources.length>0;
  }).catch(()=>{id("ai-chat-capability").textContent="AI capability unavailable.";}).finally(sync);
  id("ai-chat-new").addEventListener("click",()=>{if(!busy){newSession();consent.checked=false;sync();}});
  form.addEventListener("change",sync);
  form.addEventListener("submit",async e=>{
    e.preventDefault();if(button.disabled||!form.reportValidity())return;
    busy=true;ready=false;sync();id("ai-chat-status").textContent="Running one authorized AI request…";
    const answer=id("ai-chat-answer");answer.hidden=true;answer.textContent="";
    try{
      const result=await api("ask",{session_label:session.value,source_id:id("ai-chat-source").value,language:id("ai-chat-language").value,
                         question:id("ai-chat-question").value,confirmation:"AUTHORIZED_FICTIONAL_AI_CHAT"});
      if(!result.verified){id("ai-chat-status").textContent=result.reason||"Unconfirmed";return;}
      const exchange=result.exchange;
      answer.textContent=exchange.answer;answer.hidden=false;
      id("ai-chat-status").textContent="Turn "+exchange.turn_number+" / 3 · "+exchange.source_title+" · AI answer unverified. Copy this conversation label to continue after operator rearms and page reloads.";
    }catch(_){id("ai-chat-status").textContent="Result not confirmed. Check history and charges before rearming.";}
    finally{busy=false;consent.checked=false;sync();}
  });
})();
