(() => {
  "use strict";
  const id = name => document.getElementById(name);
  const region = id("provider-region-filter"), provider = id("directory-provider-select");
  const source = id("directory-provider-source"), dialog = id("provider-dialog");
  const form = id("provider-form"), save = id("connection-save"), list = id("provider-list-body");
  if (!region || !provider || !source || !dialog || !form || !save || !list) return;
  const setupPage=id("voice-providers").dataset.providerView==="setup";
  const requestedName=setupPage?(new URLSearchParams(window.location.search).get("name")||""):"";
  const setupStatus=id("provider-setup-status");
  const navigate=(name="")=>window.location.assign("/engage_provider_setup"+(name?"?"+new URLSearchParams({name}):""));
  function goBack(){if(busy||testing)return;const event=new Event("cancel",{cancelable:true});if(dialog.dispatchEvent(event))window.location.assign("/engage_providers");}
  const csrf = document.querySelector('meta[name="engage-csrf"]').content;
  const options = Array.from(source.options), panels = Array.from(dialog.querySelectorAll("[data-directory-panel]"));
  const fields = {connection_name:id("connection-name"),voice_country:id("connection-country"),custom_country:id("connection-custom-country"),voice_provider:id("connection-provider"),custom_provider:id("connection-custom-provider"),connection_type:id("connection-type"),sip_host:id("connection-host"),sip_port:id("connection-port"),sip_transport:id("connection-transport"),api_base_url:id("connection-api-url")};
  const countries = {PK:"Pakistan",GB:"United Kingdom",US:"United States"};
  let rows = [], loaded = false, busy = false, editing = null, selectedName = "", truncated = false;
  let credentialReady=false, credentialRequest=0, testing=false;
  const choicePanel=id("provider-new-section");
  function mark(panel,state){panel.dataset.processState=state;}
  function showStep(panel){const step=panel?.closest(".engage-process-step");if(step){step.hidden=false;step.open=true;}}
  function accountPanel(){return [id("twilio-account-panel"),id("common-account-panel"),id("connection-credential-panel")].find(panel=>!panel.hidden);}
  function invalidateDetails(){if(selectedName&&selectedName!=="Skype"){mark(form,"current");mark(id("twilio-account-panel"),"pending");mark(id("common-account-panel"),"pending");mark(id("connection-credential-panel"),"pending");}}
  mark(choicePanel,"current");mark(form,"pending");
  const testButton=id("connection-test"), authorize=id("connection-authorize");
  function updateFields() {
    const customCountry = fields.voice_country.value === "Other", customProvider = selectedName === "Other";
    const sip = ["SIP Trunk","Existing PBX"].includes(fields.connection_type.value), api = fields.connection_type.value === "Voice API";
    id("connection-custom-country-wrap").hidden = !customCountry;
    id("connection-custom-provider-wrap").hidden = !customProvider;
    fields.custom_country.required = customCountry;
    fields.custom_provider.required = customProvider;
    id("connection-sip").hidden = !sip;
    id("connection-api").hidden = !api;
    [fields.sip_host,fields.sip_port,fields.sip_transport].forEach(f => { f.disabled = !sip || busy; });
    fields.api_base_url.disabled = !api || busy;
    // Keep one native submit button; its explicit form association survives relocation.
    const footer=id("provider-save-actions");
    const hasProvider=Boolean(selectedName&&selectedName!=="Skype");
    const accountAction=hasProvider&&fields.connection_type.value
      ? id(selectedName==="Twilio"&&api?"twilio-verify":"common-verify")
      : null;
    if(accountAction){
      if(save.nextElementSibling!==accountAction)accountAction.before(save);
    }else if(save.parentElement!==footer){footer.prepend(save);}
    // Keep the separate legacy read-only verification control when enabled.
    footer.hidden=!hasProvider||(save.parentElement!==footer&&testButton.hidden);
    save.disabled = busy || testing || !loaded || !csrf || !selectedName || selectedName === "Skype";
    save.textContent=busy?"Saving…":"Save Configuration";save.setAttribute("aria-busy",String(busy));
    id("provider-details-next").disabled=busy||testing||!loaded||!selectedName||selectedName==="Skype";
    region.disabled=busy||testing||Boolean(editing)||Boolean(requestedName&&!editing);
    provider.disabled=busy||testing||Boolean(editing)||Boolean(requestedName&&!editing)||!region.value;
    id("directory-open").disabled=busy||testing||Boolean(editing)||Boolean(requestedName&&!editing)||!provider.value;
    id("provider-cancel-new")?.setAttribute("aria-disabled",String(busy||testing));
    testButton.disabled=busy||testing||!csrf||!credentialReady||!authorize.checked||!editing||selectedName!=="Twilio"||fields.connection_type.value!=="Voice API";
  }
  function filter() {
    const matches = region.value ? options.filter(o => region.value === "ALL" || o.dataset.directoryRegion === region.value || o.dataset.directoryRegion === "GLOBAL") : [];
    provider.replaceChildren(new Option(region.value ? "Select voice provider" : "Select country first",""));
    matches.forEach(o => provider.add(new Option(o.textContent.trim(),o.value)));
    provider.disabled = !region.value;
    id("directory-open").disabled = true;
    id("provider-count").textContent = region.value ? matches.length + " of " + options.length + " directory entries" : "Select a country to see available directory options.";
  }
  function publishAccount(preserveInputs=false){
    dialog.dispatchEvent(new CustomEvent("engage-provider-open",{detail:{row:editing,provider:selectedName,connectionType:fields.connection_type.value,preserveInputs}}));
  }
  function openSetup(name, row=null) {
    if (busy || testing || !name) return;
    const panel = panels.find(p => p.dataset.directoryPanel === name);
    if (!panel) return;
    panels.forEach(p => { p.hidden = p !== panel; });
    panels.forEach(p => p.querySelectorAll(".provider-setup-manual").forEach(manual => { manual.open = false; }));
    dialog.scrollTop = 0;
    editing = row;
    selectedName = name;
    mark(choicePanel,"done");mark(form,row?"done":"current");
    form.reset();
    form.hidden = name === "Skype";
    fields.voice_country.value = countries[region.value] || "";
    if (row) Object.keys(fields).forEach(k => {fields[k].value = row[k] || "";});
    else if(name==="Twilio"){fields.connection_type.value="Voice API";fields.api_base_url.value="https://api.twilio.com";}
    else if(name!=="Other"){const kind=panel.querySelector(".directory-top p")?.textContent||"";fields.connection_type.value=kind.includes("PBX")||kind.includes("phone system")?"Existing PBX":kind.includes("Programmable")||kind.includes("Voice API")?"Voice API":kind.includes("SIP")||kind.includes("trunk")?"SIP Trunk":"";}
    fields.voice_provider.value = name === "Other" ? "Manual / Custom Provider" : name;
    id("provider-form-title").textContent = row ? "Edit connection" : "New connection";
    id("connection-message").textContent = !loaded || !csrf ? "Draft storage unavailable. Manuals remain readable." : "";
    updateFields();
    if (setupPage&&!dialog.open) dialog.show();
    dialog.scrollTop = 0;
    loadCredentialStatus();
    publishAccount();
    if(setupPage){setupStatus.textContent="";queueMicrotask(()=>{const step=form.closest(".engage-process-step");if(step){step.hidden=false;step.open=true;}});}
  }
  async function api(method,data) {
    const opts = {credentials:"same-origin",cache:"no-store",headers:{"Accept":"application/json"}};
    if (data) {
      opts.method = "POST";
      opts.headers["Content-Type"] = "application/json";
      opts.headers["X-Frappe-CSRF-Token"] = csrf;
      opts.body = JSON.stringify(data);
    }
    const response = await fetch("/api/method/abenext_engage.provider_api."+method,opts);
    const result = await response.json();
    if (!response.ok || result.exc || result.exception || !("message" in result)) { const error=Error("Request failed"); error.httpStatus=response.status; const allowed=["ValidationError","PermissionError","CSRFTokenError","DoesNotExistError","LinkExistsError","TimestampMismatchError","MandatoryError","AuthenticationError"]; const type=String(result.exc_type||""); if(allowed.includes(type))error.safeType=type; throw error; }
    return result.message;
  }
  async function testApi(method,params={},post=false) {
    const opts={credentials:"same-origin",cache:"no-store",headers:{"Accept":"application/json"}};
    let path="/api/method/abenext_engage.provider_test_api."+method;
    if(post){opts.method="POST";opts.headers["Content-Type"]="application/json";opts.headers["X-Frappe-CSRF-Token"]=csrf;opts.body=JSON.stringify(params);}
    else if(Object.keys(params).length)path+="?"+new URLSearchParams(params);
    const response=await fetch(path,opts),result=await response.json();
    if(!response.ok||result.exc||result.exception||!("message" in result))throw Error("Unavailable");
    return result.message;
  }
  async function loadCredentialStatus(){
    const request=++credentialRequest;
    credentialReady=false;authorize.checked=false;mark(id("connection-credential-panel"),"pending");
    id("connection-test-result").textContent="";
    id("connection-authorize-wrap").hidden=true;
    const supported=selectedName==="Twilio"&&fields.connection_type.value==="Voice API";
    id("connection-credential-panel").hidden=true;
    testButton.hidden=true;
    id("connection-credential-id").textContent="";
    updateFields();
    if(!supported)return;
    const state=id("connection-credential-state");
    state.textContent="Checking capability…";
    try{
      const capability=await testApi("capability");
      if(request!==credentialRequest)return;
      if(!capability.enabled){id("connection-credential-panel").hidden=true;testButton.hidden=true;return;}
      id("connection-credential-panel").hidden=false;
      testButton.hidden=false;
      if(!editing||editing.connection_type!=="Voice API"){state.textContent="Save the Twilio Voice API draft first, then reopen it.";return;}
      id("connection-credential-id").textContent="Provider ID: "+editing.name+" · Use the isolated operator configuration instructions.";
      const result=await testApi("credential_status",{name:editing.name});
      if(request!==credentialRequest)return;
      state.textContent=result.state;credentialReady=result.configured===true;
      id("connection-authorize-wrap").hidden=!credentialReady;
    }catch(_){if(request===credentialRequest)state.textContent="Credential status unavailable.";}
    finally{if(request===credentialRequest)updateFields();}
  }
  authorize.addEventListener("change",updateFields);
  testButton.addEventListener("click",async()=>{
    if(testButton.disabled)return;
    testing=true;mark(id("connection-credential-panel"),"running");updateFields();id("connection-test-result").textContent="Checking account access…";
    try{
      const result=await testApi("test_connection",{name:editing.name,confirmation:"AUTHORIZED_PROVIDER_ACCOUNT_READ"},true);
      id("connection-test-result").textContent="";mark(id("connection-credential-panel"),result.verified===true?"done":"error");window.EngageNotice.report(result.state+" · "+result.reason,result.verified===true?"success":"error",result.verified===true?"Account Verified":"Verification Failed");
    }catch(_){mark(id("connection-credential-panel"),"error");id("connection-test-result").textContent="";window.EngageNotice.report("Account check not confirmed. No call was requested.","error","Verification Failed");}
    finally{testing=false;authorize.checked=false;updateFields();}
  });
  dialog.addEventListener("close",()=>{credentialRequest++;credentialReady=false;authorize.checked=false;updateFields();});
  function render() {
    const q = id("provider-list-search").value.trim().toLowerCase();
    const matches = rows.filter(r => [r.connection_name,r.voice_provider,r.custom_provider,r.voice_country,r.custom_country].some(v => String(v||"").toLowerCase().includes(q)));
    list.replaceChildren();
    matches.forEach(row => {
      const tr = document.createElement("tr");
      const nameCell=document.createElement("td"),nameLink=document.createElement("button");nameLink.type="button";nameLink.className="engage-record-name";nameLink.textContent=row.connection_name||"Unnamed connection";nameLink.disabled=busy||testing;nameLink.addEventListener("click",()=>navigate(row.name));nameCell.append(nameLink);tr.append(nameCell);
      [row.custom_provider||row.voice_provider,row.custom_country||row.voice_country,row.connection_type,row.status].forEach(value => {
        const td = document.createElement("td");td.textContent = value||"—";tr.append(td);
      });
      const td = document.createElement("td"), button = document.createElement("button");
      button.type="button";button.className="studio-reset provider-dismiss";button.textContent="Edit";
      button.disabled=busy||testing;
      button.addEventListener("click",()=>navigate(row.name));
      const actions=document.createElement("div"),remove=document.createElement("button");
      actions.className="provider-row-actions";
      remove.type="button";remove.className="provider-delete";remove.textContent="Delete";
      remove.disabled=busy||testing||!loaded||!csrf||row.status!=="Draft";
      remove.addEventListener("click",()=>deleteProvider(row));
      window.EngageNotice?.removable(remove,async()=>{const r=await api("delete_provider",{name:row.name,expected_modified:row.modified,confirmation:"DELETE_PROVIDER_DRAFT"});return r?.deleted===true?"":r?.reason||"Not confirmed. Reload the page and check.";},async()=>{try{await refresh();}catch(_){loaded=false;render();}});
      actions.append(button,remove);td.append(actions);tr.append(td);list.append(tr);
    });
    if (!matches.length) {
      const tr=document.createElement("tr"),td=document.createElement("td");td.colSpan=6;td.textContent=loaded?"No matching saved connections.":"Saved connections unavailable.";tr.append(td);list.append(tr);
    }
    id("provider-refresh").disabled=busy||testing;
    id("provider-list-status").textContent = loaded ? matches.length+" of "+rows.length+" providers"+(truncated?" (latest 100 only)":"") : "Saved connections could not be refreshed. Use Refresh List.";
  }
  async function deleteProvider(row) {
    if(busy||testing||!loaded||!csrf||row.status!=="Draft")return;
    if(!await window.EngageNotice.confirm("Delete provider connection "+row.connection_name+"? This cannot be undone."))return;
    busy=true;render();updateFields();
    const feedback=id("provider-delete-feedback");
    feedback.textContent="Deleting connection…";
    try {
      const result=await api("delete_provider",{name:row.name,expected_modified:row.modified,confirmation:"DELETE_PROVIDER_DRAFT"});
      if(!result||result.deleted!==true){feedback.textContent=result?.reason||"Deletion not confirmed. Refresh before retrying.";try{await refresh();}catch(_){loaded=false;}return;}
      rows=rows.filter(item=>item.name!==row.name);
      feedback.textContent="Provider connection deleted.";
      try{await refresh();}catch(_){loaded=false;feedback.textContent="Connection deleted. Use Refresh List to verify remaining records.";}
    }catch(error){
      const code=(Number.isInteger(error.httpStatus)?" (HTTP "+error.httpStatus+")":"")+(error.safeType?" · "+error.safeType:"");
      try{
        await refresh();
        feedback.textContent=rows.some(item=>item.name===row.name)?"Delete request failed"+code+". Connection remains saved.":"Delete request not confirmed"+code+". Connection is not in the refreshed list; verify before retrying.";
      }catch(_){loaded=false;feedback.textContent="Delete request failed"+code+". Refresh unavailable; use Refresh List before retrying.";}
    }
    finally{busy=false;render();updateFields();}
  }
  async function refresh() {
    const result = await api("list_providers");
    if (!result || !Array.isArray(result.rows)) throw Error("Invalid response");
    rows=result.rows;truncated=Boolean(result.truncated);loaded=true;render();
  }
  id("provider-refresh").addEventListener("click",async()=>{if(busy||testing)return;busy=true;render();updateFields();try{await refresh();id("provider-delete-feedback").textContent="Provider list refreshed.";}catch(_){loaded=false;id("provider-delete-feedback").textContent="Refresh unavailable. Check connection and try again.";}finally{busy=false;render();updateFields();}});
  id("provider-new").addEventListener("click",()=>navigate());
  id("provider-cancel-new")?.addEventListener("click",e=>{e.preventDefault();goBack();});
  function clearSelection(){selectedName="";editing=null;mark(choicePanel,"current");mark(form,"pending");form.reset();form.hidden=true;panels.forEach(panel=>panel.hidden=true);loadCredentialStatus();publishAccount();updateFields();}
  region.addEventListener("change",()=>{if(!setupPage||editing||busy||testing)return;clearSelection();filter();updateFields();});
  provider.addEventListener("change",()=>{if(!setupPage||editing||busy||testing)return;clearSelection();updateFields();});
  id("directory-open").addEventListener("click",()=>{if(setupPage&&!editing)openSetup(provider.value);});
  id("provider-list-search").addEventListener("input",render);
  form.addEventListener("input",invalidateDetails);
  form.addEventListener("change",invalidateDetails);
  id("provider-details-next").addEventListener("click",()=>{if(!form.reportValidity())return;mark(form,"done");id("connection-message").textContent="Connection details checked. Save Configuration to store them.";showStep(accountPanel());});
  fields.voice_country.addEventListener("change",updateFields);
  fields.connection_type.addEventListener("change",()=>{updateFields();loadCredentialStatus();publishAccount();});
  dialog.addEventListener("cancel",e=>{if(busy||testing)e.preventDefault();});
  dialog.addEventListener("submit",e=>{if((busy||testing) && e.target!==form)e.preventDefault();});
  form.addEventListener("submit",async e=>{
    e.preventDefault();
    if (busy||testing||!loaded||!csrf||!form.reportValidity()||!selectedName||selectedName==="Skype")return;
    const payload=Object.fromEntries(Object.entries(fields).map(([k,v])=>[k,v.value]));
    payload.voice_provider=selectedName;
    if(editing){payload.name=editing.name;payload.expected_modified=editing.modified;}
    const account=true;
    const intent={plan:null};
    if(account){
      dialog.dispatchEvent(new CustomEvent("engage-account-save-plan",{detail:intent}));
      if(!intent.plan){
        if(!intent.handled)id("connection-message").textContent="Account configuration is unavailable. Refresh the application before saving.";
        showStep(accountPanel());return;
      }
    }
    busy=true;mark(form,"running");render();updateFields();id("connection-message").textContent="Saving configuration…";
    try {
      const result=await api("save_provider",payload);
      if(!result||!result.name)throw Error("Save unconfirmed");
      editing=result;mark(form,"done");
      rows=[result,...rows.filter(item=>item.name!==result.name)].slice(0,100);
      id("provider-form-title").textContent="Edit connection";
      const keepOpen=true;
      // Retain the confirmed identity before any credential write.
      let complete=true;
      if(account)complete=await intent.plan.apply(result);
      id("provider-delete-feedback").textContent=complete?"Provider configuration saved successfully.":"Provider details saved; credential save not confirmed.";
      id("connection-message").textContent=complete?"Provider configuration saved successfully.":"Provider details saved; see account configuration message.";
      try{await refresh();}catch(_){loaded=false;id("connection-message").textContent="Provider details saved. Use Refresh List to verify the list.";}
      if(setupPage){window.history.replaceState(null,"","/engage_provider_setup?"+new URLSearchParams({name:result.name}));setupStatus.textContent=complete?"Connection saved. Review account verification next.":"Connection saved. Review the account configuration message.";showStep(accountPanel());}
      if(!keepOpen){dialog.close();region.value="";filter();}
    }catch(error){
      if(intent.plan)intent.plan.fail();mark(form,"error");
      try{await refresh();}catch(_){loaded=false;}
      // An unconfirmed create must not be blindly retried. Close and inspect the refreshed list.
      if(!editing){loaded=false;setupStatus.textContent="Provider save not confirmed. Return to the list and check for the connection before creating again.";id("connection-message").textContent=setupStatus.textContent;}
      else{id("connection-message").textContent="Provider save not confirmed. Close and reopen the saved connection before retrying.";loaded=false;}
    }
    finally{if(intent.plan)intent.plan.finish();busy=false;render();updateFields();}
  });
  filter();
  if(setupPage){dialog.show();setupStatus.textContent="Loading provider setup…";}
  refresh().then(()=>{if(!setupPage)return;if(requestedName){const row=rows.find(item=>item.name===requestedName);if(!row){setupStatus.textContent="Saved connection not found in the loaded list. Return to Voice Providers and refresh.";return;}region.value=Object.keys(countries).find(k=>countries[k]===row.voice_country)||"ALL";filter();if(!Array.from(provider.options).some(o=>o.value===row.voice_provider))provider.add(new Option(row.voice_provider,row.voice_provider));provider.value=row.voice_provider;openSetup(row.voice_provider,row);}else{setupStatus.textContent="";region.value="ALL";filter();}}).catch(()=>{loaded=false;if(setupPage)setupStatus.textContent="Connection list unavailable. Return to the list and retry.";}).finally(()=>{render();updateFields();});
})();
