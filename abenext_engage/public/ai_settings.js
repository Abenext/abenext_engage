(() => {
  "use strict";
  const id=key=>document.getElementById(key),form=id("ai-settings-form");
  if(!form)return;
  const fields={ai_provider:id("ai-provider"),realtime_model:id("ai-model"),voice:id("ai-voice")};
  const csrf=document.querySelector('meta[name="engage-csrf"]')?.content;
  const status=id("ai-status"),test=id("ai-test"),authorize=id("ai-authorize");
  let ready=false,busy=false,capable=false,saved=null;
  const values=()=>Object.fromEntries(Object.entries(fields).map(([k,v])=>[k,v.value]));
  function sync(){
    Object.values(fields).forEach(f=>f.disabled=!ready||busy||!csrf);
    id("ai-save").disabled=!ready||busy||!csrf;
    test.disabled=!ready||busy||!csrf||!capable||!authorize.checked||JSON.stringify(values())!==JSON.stringify(saved);
  }
  async function api(method,payload){
    const opts={credentials:"same-origin",cache:"no-store",headers:{"Accept":"application/json"}};
    if(payload){opts.method="POST";opts.headers["Content-Type"]="application/json";opts.headers["X-Frappe-CSRF-Token"]=csrf;opts.body=JSON.stringify(payload);}
    const response=await fetch("/api/method/abenext_engage.ai_api."+method,opts),result=await response.json();
    if(!response.ok||result.exc||result.exception||!("message" in result))throw Error("Unavailable");
    return result.message;
  }
  function fill(data){Object.keys(fields).forEach(k=>{fields[k].value=data[k];});saved=values();}
  api("get_settings").then(data=>{
    fill(data.settings);capable=data.test_enabled===true&&data.credential?.configured===true;
    id("ai-credential").textContent=data.credential?.state||"Unavailable";
    id("ai-authorize-wrap").hidden=!capable;ready=true;status.textContent="Saved configuration loaded.";
  }).catch(()=>{status.textContent="AI schema or workers unavailable.";}).finally(sync);
  form.addEventListener("change",()=>{authorize.checked=false;id("ai-result").textContent="";sync();});
  authorize.addEventListener("change",sync);
  form.addEventListener("submit",async e=>{
    e.preventDefault();if(!ready||busy||!csrf)return;
    const payload=values();busy=true;authorize.checked=false;sync();status.textContent="Saving…";
    try{fill(await api("save_settings",{values:payload}));status.textContent="Configuration saved.";}
    catch(_){ready=false;status.textContent="Save not confirmed. Reload and check.";}
    finally{busy=false;sync();}
  });
  test.addEventListener("click",async()=>{
    if(test.disabled)return;busy=true;sync();id("ai-result").textContent="Checking session…";
    try{const result=await api("test_connection",{confirmation:"AUTHORIZED_AI_SESSION_TEST"});id("ai-result").textContent=result.state+" · "+result.reason;}
    catch(_){id("ai-result").textContent="Session check not confirmed.";}
    finally{busy=false;authorize.checked=false;sync();}
  });
})();
