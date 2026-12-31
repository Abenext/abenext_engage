(() => {
  "use strict";
  const id=k=>document.getElementById(k),form=id("ai-settings-form");
  if(!form)return;
  const fields={ai_provider:id("ai-provider"),realtime_model:id("ai-model"),voice:id("ai-voice")};
  const csrf=document.querySelector('meta[name="engage-csrf"]')?.content;
  const status=id("ai-status"),test=id("ai-test"),authorize=id("ai-authorize");
  const notify=(text,kind="error",title=null)=>{if(window.EngageNotice?.report)window.EngageNotice.report(text,kind,title);else console.warn(text);return text;};
  const key=id("gemini-key"),consent=id("gemini-consent"),remove=id("gemini-remove");
  const pk=id("ai-profile-key"),pe=id("ai-profile-endpoint"),pm=id("ai-profile-model"),pv=id("ai-profile-voice"),pc=id("ai-profile-consent"),pr=id("ai-profile-remove");
  let busyStep=0, failedStep=0; let ready=false,busy=false,saved=null,providers=[],profiles={},geminiEnabled=false,geminiCredential={};
  const isGemini=()=>fields.ai_provider.value==="Google Gemini";
  const values=()=>Object.fromEntries(Object.entries(fields).map(([k,v])=>[k,v.value]));
  const chosen=()=>providers.find(p=>p.name===fields.ai_provider.value);
  const profile=()=>profiles[fields.ai_provider.value];
  const paintKey=window.EngageStoredSecret.bind(key,{kind:"gemini",stored:()=>geminiCredential.configured===true,empty:"Enter Gemini API Key"});
  const paintProfileKey=window.EngageStoredSecret.bind(pk,{kind:"ai_profile",name:()=>fields.ai_provider.value,stored:()=>profile()?.key_stored===true,empty:"Enter API key if required"});
  function options(field,items,selected){field.replaceChildren(...items.map(v=>new Option(v,v)));if(items.includes(selected))field.value=selected;}
  function updateChoices(model,voice){
    const p=chosen();if(!p)return;
    options(fields.realtime_model,p.models,model);options(fields.voice,p.voices,voice);
    id("ai-provider-description").textContent=p.category+" · "+p.description;
    id("ai-adapter-status").textContent=isGemini()?"Account setup available — audio runtime pending":"Account profile setup — live runtime pending";
  }
  function fillProfile(){
    const p=profile();pk.value="";pc.checked=false;pe.value=p?.endpoint||"";pm.value=p?.model||"";pv.value=p?.voice||"";
  }
  const dirty=p=>!!(p&&(!p.configured||pk.value||pe.value!==(p.endpoint||"")||pm.value!==(p.model||"")||pv.value!==(p.voice||"")));
  function paintSteps(unchanged,credential,p){
    const selected=ready&&unchanged;
    const account=selected&&credential?.configured===true&&!key.value&&!dirty(p);
    const verified=account&&credential?.verified===true;
    const done=[selected,account,verified];
    const names=["Selection matches settings","Account saved","Connection verified"];
    const first=done.findIndex(v=>!v);
    done.forEach((value,index)=>{
      const n=index+1,step=id("ai-step-"+n);
      if(!step)return;
      const state=busyStep===n?"running":failedStep===n?"error":value?"done":index===first?"current":"pending";
      step.dataset.state=state;
      step.querySelector(".engage-process-marker").textContent=String(n);
      id("ai-step-"+n+"-state").textContent=state==="done"?names[index]:state==="running"?"Processing…":state==="error"?"Check result":state==="current"?"Next":"Pending";
    });
    id("ai-progress-count").textContent=done.filter(Boolean).length+" of 3 completed";
  }
  function sync(){
    const blocked=!ready||busy||!csrf, g=isGemini(),p=profile(),supported=chosen()?.configuration_available===true;
    Object.values(fields).forEach(el=>el.disabled=blocked);
    fields.realtime_model.disabled=fields.voice.disabled=blocked||!supported;
    id("gemini-key-section").hidden=!g;
    key.disabled=consent.disabled=blocked||!geminiEnabled||!g;
    if(key.type==="password")paintKey();
    remove.disabled=key.disabled||!geminiCredential.configured;
    id("gemini-key-status").textContent=!ready?status.textContent:geminiCredential.state||"Unavailable";
    id("ai-profile-section").hidden=!p;
    id("ai-profile-title").textContent=fields.ai_provider.value+" Account Configuration";
    id("ai-profile-status").textContent=p?.state||"";
    id("ai-profile-endpoint-wrap").hidden=!p?.endpoint_needed;
    if(pk.type==="password")paintProfileKey();
    [pk,pe,pm,pv,pc,pr].forEach(el=>el.disabled=blocked||!p?.enabled||!window.isSecureContext);
    pr.disabled=pr.disabled||!p?.configured;
    const actions=id("ai-account-actions"),target=g?id("gemini-key-section"):p?id("ai-profile-section"):id("ai-step-2").querySelector(".engage-process-body");
    if(actions.parentElement!==target){
      if(g||p)target.append(actions);else target.insertBefore(actions,status);
    }
    remove.hidden=!g;remove.style.display=g?"":"none";
    pr.hidden=g||!p;pr.style.display=g||!p?"none":"";
    id("ai-save").disabled=blocked;
    const unchanged=JSON.stringify(values())===JSON.stringify(saved);
    const canVerify=g?geminiEnabled&&geminiCredential.configured===true&&!key.value:!!(p?.enabled&&p.configured&&p.can_verify&&!dirty(p));
    test.disabled=blocked||!canVerify||!authorize.checked||!unchanged;
    id("ai-authorize-wrap").hidden=!canVerify||!unchanged;
    const credential=g?geminiCredential:p;
    id("ai-credential").textContent=credential?.state||"Unavailable";
    id("ai-credential").classList.toggle("engage-verified",credential?.verified===true&&unchanged&&!key.value&&!dirty(p));
    if(credential?.verified===true&&unchanged&&!key.value&&!dirty(p))id("ai-credential").textContent+=" · Last verified: "+credential.verified_at+" UTC";
    else if(credential?.verified===true)id("ai-credential").textContent="Configuration changed — verify after saving.";
    paintSteps(unchanged,credential,p);
  }
  async function api(method,payload,ns="ai_api"){
    const opts={credentials:"same-origin",cache:"no-store",headers:{Accept:"application/json"}};
    if(payload){opts.method="POST";opts.headers["Content-Type"]="application/json";opts.headers["X-Frappe-CSRF-Token"]=csrf;opts.body=JSON.stringify(payload);}
    const response=await fetch("/api/method/abenext_engage."+ns+"."+method,opts),result=await response.json();
    if(!response.ok||result.exc||result.exception||!("message" in result))throw Error("Unavailable");
    return result.message;
  }
  function fill(data){
    if(data.configuration_revision!==4||!Array.isArray(data.providers)||!data.profiles){const e=Error("Application server update required");e.stale=true;throw e;}
    providers=data.providers;profiles=data.profiles;
    options(fields.ai_provider,providers.map(p=>p.name),data.settings.ai_provider);
    updateChoices(data.settings.realtime_model,data.settings.voice);
    saved=Object.fromEntries(Object.keys(fields).map(k=>[k,data.settings[k]]));
    geminiEnabled=data.gemini_enabled===true&&window.isSecureContext;
    geminiCredential=data.gemini_credential||{};
    fillProfile();ready=true;
  }
  id("ai-step-next").addEventListener("click",()=>{id("ai-step-2").open=true;id("ai-step-2").querySelector("summary").focus();});
  api("get_settings").then(data=>{fill(data);status.textContent="Saved configuration loaded.";}).catch(e=>{ready=false;status.textContent=e.stale?"Application server update required. Reload web workers.":"AI configuration unavailable.";id("ai-adapter-status").textContent=status.textContent;notify(status.textContent);}).finally(sync);
  fields.ai_provider.addEventListener("change",()=>{failedStep=0;key.value="";consent.checked=false;updateChoices();fillProfile();authorize.checked=false;id("ai-result").textContent="";id("ai-result").classList.remove("engage-verified");sync();});
  form.addEventListener("change",()=>{authorize.checked=false;id("ai-result").textContent="";sync();});
  [key,pk,pe,pm,pv].forEach(el=>el.addEventListener("input",()=>{authorize.checked=false;sync();}));
  authorize.addEventListener("change",sync);
  async function clear(g){
    if((g?remove:pr).disabled||!await window.EngageNotice.confirm("Remove the stored account configuration?"))return;
    busy=true;(g?remove:pr).setAttribute("aria-busy","true");busyStep=2;failedStep=0;sync();
    try{await api("clear",g?{confirmation:"REMOVE_GEMINI_KEY"}:{provider:fields.ai_provider.value,confirmation:"REMOVE_AI_PROFILE"},g?"gemini_setup":"ai_profile_api");fill(await api("get_settings"));key.value="";status.textContent=notify("Account configuration removed.","success");}
    catch(_){failedStep=2;status.textContent=notify("Removal not confirmed. Reload to check.");}finally{(g?remove:pr).removeAttribute("aria-busy");busy=false;busyStep=0;sync();}
  }
  remove.addEventListener("click",()=>clear(true));pr.addEventListener("click",()=>clear(false));
  form.addEventListener("submit",async e=>{
    e.preventDefault();if(!ready||busy||!csrf)return;
    const payload=values(),g=isGemini(),p=profile(),newKey=g?key.value.trim():"";
    if(g&&!newKey&&!geminiCredential.configured){status.textContent=notify("Enter your Gemini API key before saving.","warning","API Key Required");return;}
    const changed=dirty(p),profileValues=p?{key:pk.value.trim(),endpoint:p.endpoint_needed?pe.value:"",model:pm.value,voice:pv.value}:null;
    if(g&&newKey&&!consent.checked){status.textContent=notify("Please check ‘I authorize encrypted storage of this key’ before saving.","warning");return;}
    if(newKey&&!geminiEnabled){status.textContent=notify("Authorize secure API key storage before saving.");return;}
    if(changed&&(!p.enabled||!pc.checked||!window.isSecureContext)){status.textContent=notify("Authorize secure account storage before saving.");return;}
    if(changed&&(!pm.value.trim()||(p.endpoint_needed&&!pe.value.trim())||(p.key_needed&&!p.key_stored&&!pk.value.trim()))){status.textContent=notify("Enter required account model, endpoint and API key.");return;}
    busy=true;id("ai-save").setAttribute("aria-busy","true");busyStep=2;failedStep=0;authorize.checked=false;sync();status.textContent="Saving…";
    let metadataSaved=false;
    try{
      await api("save_settings",{values:payload});metadataSaved=true;
      let outcome=null;
      if(newKey)outcome=await api("configure",{api_key:newKey,confirmation:"AUTHORIZE_GEMINI_KEY_STORAGE"},"gemini_setup");
      if(changed)outcome=await api("configure",{provider:payload.ai_provider,profile:profileValues,confirmation:"AUTHORIZE_AI_PROFILE_STORAGE"},"ai_profile_api");
      fill(await api("get_settings"));
      status.textContent=outcome&&outcome.saved!==true?"Provider settings saved; "+(outcome.reason||"Account storage not confirmed."):g?(geminiCredential.configured?"Configuration and API key saved. Verify AI Connection next.":"Model settings saved; API key not configured."):profile()?.configured?"Account configuration saved successfully. Live runtime pending.":"Provider preference saved.";
      if(outcome&&outcome.saved!==true)failedStep=2;
      else {id("ai-step-3").open=true;}
      notify(status.textContent,outcome&&outcome.saved!==true?"error":g&&!geminiCredential.configured?"warning":"success",outcome&&outcome.saved!==true?"Configuration incomplete":g&&!geminiCredential.configured?"API Key Required":"Configuration Saved");
    }catch(_){failedStep=2;ready=false;status.textContent=metadataSaved?"Provider settings saved; account save not confirmed. Reload to check.":"Save not confirmed. Reload and check saved configuration.";notify(status.textContent);}
    finally{id("ai-save").removeAttribute("aria-busy");key.value="";consent.checked=false;pk.value="";pc.checked=false;busy=false;busyStep=0;sync();}
  });
  test.addEventListener("click",async()=>{
    if(test.disabled)return;busy=true;test.setAttribute("aria-busy","true");busyStep=3;failedStep=0;sync();id("ai-result").textContent="Checking account access…";
    try{const result=isGemini()?await api("verify",{confirmation:"AUTHORIZE_GEMINI_MODEL_READ"},"gemini_setup"):await api("verify",{provider:fields.ai_provider.value,confirmation:"AUTHORIZE_AI_PROFILE_READ"},"ai_profile_api");id("ai-result").textContent=result.state+" · "+result.reason;notify(id("ai-result").textContent,result.verified===true?"success":"error",result.verified===true?"Connection Verified":"Connection Failed");if(result.verified===true)id("ai-result").classList.add("engage-verified");else {failedStep=3;id("ai-result").classList.remove("engage-verified");}
      const refreshed=await api("get_settings");fill(refreshed);}
    catch(_){failedStep=3;id("ai-result").textContent=notify("Account check not confirmed.");}
    finally{test.removeAttribute("aria-busy");busy=false;busyStep=0;authorize.checked=false;sync();}
  });
})();
