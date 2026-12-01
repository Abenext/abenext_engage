(() => {
  "use strict";
  const id=key=>document.getElementById(key),form=id("ai-settings-form");
  if(!form)return;
  const fields={ai_provider:id("ai-provider"),realtime_model:id("ai-model"),voice:id("ai-voice")};
  const csrf=document.querySelector('meta[name="engage-csrf"]')?.content;
  const status=id("ai-status"),test=id("ai-test"),authorize=id("ai-authorize");
  let ready=false,busy=false,capable=false,saved=null,providers=[],geminiEnabled=false,geminiCredential={};
  const key=id("gemini-key"),consent=id("gemini-consent"),remove=id("gemini-remove");
  const isGemini=()=>fields.ai_provider.value==="Google Gemini";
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
    id("ai-adapter-status").textContent=p.adapter_available?"Isolated adapter available":p.configuration_available?"Account setup available — audio runtime pending":"Adapter pending — preference only";
  }
  function sync(){
    Object.values(fields).forEach(f=>f.disabled=!ready||busy||!csrf);
    const gemini=isGemini(), supported=chosen()?.configuration_available===true;
    id("gemini-key-section").hidden=!gemini;
    key.disabled=consent.disabled=!ready||busy||!geminiEnabled||!gemini||!csrf;
    remove.disabled=key.disabled||!geminiCredential.configured;
    key.placeholder=geminiCredential.configured?"Stored — enter only to replace":"Enter Gemini API Key";
    id("gemini-key-status").textContent=!ready?status.textContent:geminiCredential.state||"Unavailable";
    fields.realtime_model.disabled=fields.realtime_model.disabled||!supported;
    fields.voice.disabled=fields.voice.disabled||!supported;
    id("ai-save").disabled=!ready||busy||!csrf;
    const unchanged=JSON.stringify(values())===JSON.stringify(saved);
    const canVerify=gemini?geminiEnabled&&geminiCredential.configured===true&&!key.value:capable;
    test.disabled=!ready||busy||!csrf||!supported||!canVerify||!authorize.checked||!unchanged;
    id("ai-authorize-wrap").hidden=!supported||!canVerify||!unchanged;
    id("ai-credential").textContent=gemini?(geminiCredential.state||"Unavailable"):!supported?"Integration adapter pending. No credential or network request required.":!unchanged?"Save configuration to check connection availability.":id("ai-credential").dataset.savedState||"Unavailable";
  }
  async function api(method,payload,namespace="ai_api"){
    const opts={credentials:"same-origin",cache:"no-store",headers:{"Accept":"application/json"}};
    if(payload){opts.method="POST";opts.headers["Content-Type"]="application/json";opts.headers["X-Frappe-CSRF-Token"]=csrf;opts.body=JSON.stringify(payload);}
    const response=await fetch("/api/method/abenext_engage."+namespace+"."+method,opts),result=await response.json();
    if(!response.ok||result.exc||result.exception||!("message" in result))throw Error("Unavailable");
    return result.message;
  }
  function fill(data){
    if(data.configuration_revision!==2 || !Array.isArray(data.providers) || !data.providers.some(p=>p.name==="Google Gemini"&&p.configuration_available===true) || typeof data.gemini_enabled!=="boolean"){
      const error=Error("Application server update required");error.stale=true;throw error;
    }
    providers=data.providers;
    options(fields.ai_provider,providers.map(p=>p.name),data.settings.ai_provider);
    updateChoices(data.settings.realtime_model,data.settings.voice);
    saved=Object.fromEntries(Object.keys(fields).map(k=>[k,data.settings[k]]));
    geminiEnabled=data.gemini_enabled===true&&window.isSecureContext;
    geminiCredential=data.gemini_credential||{};
    capable=data.test_enabled===true&&data.credential?.configured===true;
    id("ai-credential").dataset.savedState=data.credential?.state||"Unavailable";
    ready=true;
  }
  api("get_settings").then(data=>{fill(data);status.textContent="Saved configuration loaded.";})
    .catch(error=>{ready=false;status.textContent=error.stale?"Application server update required. Administrator must reload web workers and reopen this page.":"AI configuration unavailable. Check schema update and web workers.";id("ai-adapter-status").textContent=status.textContent;}).finally(sync);
  fields.ai_provider.addEventListener("change",()=>{key.value="";consent.checked=false;updateChoices();authorize.checked=false;id("ai-result").textContent="";sync();});
  form.addEventListener("change",()=>{authorize.checked=false;id("ai-result").textContent="";sync();});
  authorize.addEventListener("change",sync);
  key.addEventListener("input",sync);
  remove.addEventListener("click",async()=>{if(remove.disabled||!window.confirm("Remove the stored Gemini API key?"))return;busy=true;sync();try{await api("clear",{confirmation:"REMOVE_GEMINI_KEY"},"gemini_setup");fill(await api("get_settings"));status.textContent="Gemini API key removed.";}catch(_){status.textContent="Removal not confirmed. Reload to check.";}finally{busy=false;sync();}});
  form.addEventListener("submit",async e=>{
    e.preventDefault();if(!ready||busy||!csrf)return;
    const payload=values(), newKey=isGemini()?key.value:"";
    if(newKey&&(!geminiEnabled||!consent.checked)){status.textContent="Authorize secure API key storage before saving.";return;}
    busy=true;authorize.checked=false;sync();status.textContent="Saving…";
    try{
      await api("save_settings",{values:payload});
      let outcome=null;
      if(newKey){outcome=await api("configure",{api_key:newKey,confirmation:"AUTHORIZE_GEMINI_KEY_STORAGE"},"gemini_setup");}
      fill(await api("get_settings"));
      status.textContent=outcome&&outcome.saved!==true?"Model settings saved; "+(outcome.reason||"API key not saved."):isGemini()?(geminiCredential.configured?"Configuration and API key saved. Verify AI Connection next.":"Model settings saved; API key not configured."):chosen()?.adapter_available?"Configuration saved successfully.":"Provider preference saved successfully. Integration adapter pending.";
    }catch(_){ready=false;status.textContent="Save not confirmed. Reload and check the saved configuration.";}
    finally{key.value="";consent.checked=false;busy=false;sync();}
  });
  test.addEventListener("click",async()=>{
    if(test.disabled)return;busy=true;sync();id("ai-result").textContent="Checking session…";
    try{const result=isGemini()?await api("verify",{confirmation:"AUTHORIZE_GEMINI_MODEL_READ"},"gemini_setup"):await api("test_connection",{confirmation:"AUTHORIZED_AI_SESSION_TEST"});id("ai-result").textContent=result.state+" · "+result.reason;}
    catch(_){id("ai-result").textContent="Session check not confirmed.";}
    finally{busy=false;authorize.checked=false;sync();}
  });
})();
