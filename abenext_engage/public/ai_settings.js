(() => {
  "use strict";
  const id=key=>document.getElementById(key),form=id("ai-settings-form");
  if(!form)return;
  const fields={ai_provider:id("ai-provider"),realtime_model:id("ai-model"),voice:id("ai-voice")};
  const csrf=document.querySelector('meta[name="engage-csrf"]')?.content;
  const status=id("ai-status"),test=id("ai-test"),authorize=id("ai-authorize");
  let ready=false,busy=false,capable=false,saved=null,providers=[];
  const values=()=>Object.fromEntries(Object.entries(fields).map(([k,v])=>[k,v.value]));
  const chosen=()=>providers.find(p=>p.name===fields.ai_provider.value);
  function options(field,items,selected){
    field.replaceChildren(...items.map(value=>new Option(value,value)));
    if(items.includes(selected))field.value=selected;
  }
  function updateChoices(model,voice){
    const p=chosen();if(!p)return;
    options(fields.realtime_model,p.models,model);
    options(fields.voice,p.voices,voice);
    id("ai-provider-description").textContent=p.category+" · "+p.description;
    id("ai-adapter-status").textContent=p.adapter_available?"Isolated adapter available":"Adapter pending — preference only";
  }
  function sync(){
    Object.values(fields).forEach(f=>f.disabled=!ready||busy||!csrf);
    const supported=chosen()?.adapter_available===true;
    fields.realtime_model.disabled=fields.realtime_model.disabled||!supported;
    fields.voice.disabled=fields.voice.disabled||!supported;
    id("ai-save").disabled=!ready||busy||!csrf;
    const unchanged=JSON.stringify(values())===JSON.stringify(saved);
    test.disabled=!ready||busy||!csrf||!supported||!capable||!authorize.checked||!unchanged;
    id("ai-authorize-wrap").hidden=!supported||!capable||!unchanged;
    id("ai-credential").textContent=!supported?"Integration adapter pending. No credential or network request required.":!unchanged?"Save configuration to check connection availability.":id("ai-credential").dataset.savedState||"Unavailable";
  }
  async function api(method,payload){
    const opts={credentials:"same-origin",cache:"no-store",headers:{"Accept":"application/json"}};
    if(payload){opts.method="POST";opts.headers["Content-Type"]="application/json";opts.headers["X-Frappe-CSRF-Token"]=csrf;opts.body=JSON.stringify(payload);}
    const response=await fetch("/api/method/abenext_engage.ai_api."+method,opts),result=await response.json();
    if(!response.ok||result.exc||result.exception||!("message" in result))throw Error("Unavailable");
    return result.message;
  }
  function fill(data){
    if(!Array.isArray(data.providers)||!data.providers.length)throw Error("Server update required");
    providers=data.providers;
    options(fields.ai_provider,providers.map(p=>p.name),data.settings.ai_provider);
    updateChoices(data.settings.realtime_model,data.settings.voice);
    saved=values();
    capable=data.test_enabled===true&&data.credential?.configured===true;
    id("ai-credential").dataset.savedState=data.credential?.state||"Unavailable";
    ready=true;
  }
  api("get_settings").then(data=>{fill(data);status.textContent="Saved configuration loaded.";})
    .catch(()=>{status.textContent="AI configuration unavailable. Check schema update and web workers.";}).finally(sync);
  fields.ai_provider.addEventListener("change",()=>{updateChoices();authorize.checked=false;id("ai-result").textContent="";sync();});
  form.addEventListener("change",()=>{authorize.checked=false;id("ai-result").textContent="";sync();});
  authorize.addEventListener("change",sync);
  form.addEventListener("submit",async e=>{
    e.preventDefault();if(!ready||busy||!csrf)return;
    const payload=values();busy=true;authorize.checked=false;sync();status.textContent="Saving…";
    try{
      await api("save_settings",{values:payload});
      fill(await api("get_settings"));
      status.textContent=chosen()?.adapter_available?"Configuration saved successfully.":"Provider preference saved successfully. Integration adapter pending.";
    }catch(_){ready=false;status.textContent="Save not confirmed. Reload and check the saved configuration.";}
    finally{busy=false;sync();}
  });
  test.addEventListener("click",async()=>{
    if(test.disabled)return;busy=true;sync();id("ai-result").textContent="Checking session…";
    try{const result=await api("test_connection",{confirmation:"AUTHORIZED_AI_SESSION_TEST"});id("ai-result").textContent=result.state+" · "+result.reason;}
    catch(_){id("ai-result").textContent="Session check not confirmed.";}
    finally{busy=false;authorize.checked=false;sync();}
  });
})();
