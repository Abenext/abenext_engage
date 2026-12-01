(() => {
  "use strict";
  const id = name => document.getElementById(name);
  const region = id("provider-region-filter"), provider = id("directory-provider-select");
  const source = id("directory-provider-source"), dialog = id("provider-dialog");
  const form = id("provider-form"), save = id("connection-save"), list = id("provider-list-body");
  if (!region || !provider || !source || !dialog || !form || !save || !list) return;
  const csrf = document.querySelector('meta[name="engage-csrf"]').content;
  const options = Array.from(source.options), panels = Array.from(dialog.querySelectorAll("[data-directory-panel]"));
  const fields = {connection_name:id("connection-name"),voice_country:id("connection-country"),custom_country:id("connection-custom-country"),voice_provider:id("connection-provider"),custom_provider:id("connection-custom-provider"),connection_type:id("connection-type"),sip_host:id("connection-host"),sip_port:id("connection-port"),sip_transport:id("connection-transport"),api_base_url:id("connection-api-url")};
  const countries = {PK:"Pakistan",GB:"United Kingdom",US:"United States"};
  let rows = [], loaded = false, busy = false, editing = null, selectedName = "", truncated = false;
  let credentialReady=false, credentialRequest=0, testing=false;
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
    id("provider-save-actions").hidden=!selectedName||selectedName==="Skype";
    save.disabled = busy || testing || !loaded || !csrf || !selectedName || selectedName === "Skype";
    save.textContent=busy?"Saving…":"Save Configuration";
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
    if (!dialog.open) dialog.showModal();
    dialog.scrollTop = 0;
    loadCredentialStatus();
    publishAccount();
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
    credentialReady=false;authorize.checked=false;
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
    testing=true;updateFields();id("connection-test-result").textContent="Checking account access…";
    try{
      const result=await testApi("test_connection",{name:editing.name,confirmation:"AUTHORIZED_PROVIDER_ACCOUNT_READ"},true);
      id("connection-test-result").textContent=result.state+" · "+result.reason;
    }catch(_){id("connection-test-result").textContent="Account check not confirmed. No call was requested.";}
    finally{testing=false;authorize.checked=false;updateFields();}
  });
  dialog.addEventListener("close",()=>{credentialRequest++;credentialReady=false;authorize.checked=false;updateFields();});
  function render() {
    const q = id("provider-list-search").value.trim().toLowerCase();
    const matches = rows.filter(r => [r.connection_name,r.voice_provider,r.custom_provider,r.voice_country,r.custom_country].some(v => String(v||"").toLowerCase().includes(q)));
    list.replaceChildren();
    matches.forEach(row => {
      const tr = document.createElement("tr");
      [row.connection_name,row.custom_provider||row.voice_provider,row.custom_country||row.voice_country,row.connection_type,row.status].forEach(value => {
        const td = document.createElement("td");td.textContent = value||"—";tr.append(td);
      });
      const td = document.createElement("td"), button = document.createElement("button");
      button.type="button";button.className="studio-reset provider-dismiss";button.textContent="Edit";
      button.disabled=busy||testing;
      button.addEventListener("click",()=>openSetup(row.voice_provider,row));
      const actions=document.createElement("div"),remove=document.createElement("button");
      actions.className="provider-row-actions";
      remove.type="button";remove.className="provider-delete";remove.textContent="Delete";
      remove.disabled=busy||testing||!loaded||!csrf||row.status!=="Draft";
      remove.addEventListener("click",()=>deleteProvider(row));
      actions.append(button,remove);td.append(actions);tr.append(td);list.append(tr);
    });
    if (!matches.length) {
      const tr=document.createElement("tr"),td=document.createElement("td");td.colSpan=6;td.textContent=loaded?"No matching saved connections.":"Saved connections unavailable.";tr.append(td);list.append(tr);
    }
    id("provider-refresh").disabled=busy||testing;
    id("provider-list-status").textContent = loaded ? matches.length+" of "+rows.length+" saved drafts"+(truncated?" (latest 100 only)":"") : "Saved connections could not be refreshed. Use Refresh List.";
  }
  async function deleteProvider(row) {
    if(busy||testing||!loaded||!csrf||row.status!=="Draft")return;
    if(!window.confirm("Delete provider connection "+row.connection_name+"? This cannot be undone."))return;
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
  id("provider-new").addEventListener("click",()=>{id("provider-new-section").hidden=false;region.value="";filter();region.focus();});
  id("provider-cancel-new").addEventListener("click",()=>{id("provider-new-section").hidden=true;region.value="";filter();id("provider-new").focus();});
  region.addEventListener("change",filter);
  provider.addEventListener("change",()=>{id("directory-open").disabled=!provider.value;openSetup(provider.value);});
  id("directory-open").addEventListener("click",()=>openSetup(provider.value));
  id("provider-list-search").addEventListener("input",render);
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
        return;
      }
    }
    busy=true;render();updateFields();id("connection-message").textContent="Saving configuration…";
    try {
      const result=await api("save_provider",payload);
      if(!result||!result.name)throw Error("Save unconfirmed");
      editing=result;
      rows=[result,...rows.filter(item=>item.name!==result.name)].slice(0,100);
      id("provider-form-title").textContent="Edit connection";
      const keepOpen=true;
      // Retain the confirmed identity before any credential write.
      let complete=true;
      if(account)complete=await intent.plan.apply(result);
      id("provider-delete-feedback").textContent=complete?"Provider configuration saved successfully.":"Provider details saved; credential save not confirmed.";
      id("connection-message").textContent=complete?"Provider configuration saved successfully.":"Provider details saved; see account configuration message.";
      try{await refresh();}catch(_){loaded=false;id("connection-message").textContent="Provider details saved. Use Refresh List to verify the list.";}
      id("provider-new-section").hidden=true;
      if(!keepOpen){dialog.close();region.value="";filter();}
    }catch(error){
      if(intent.plan)intent.plan.fail();
      try{await refresh();}catch(_){loaded=false;}
      // An unconfirmed create must not be blindly retried. Close and inspect the refreshed list.
      if(!editing){dialog.close();id("provider-delete-feedback").textContent="Provider save not confirmed. Check the refreshed list before creating again.";}
      else{id("connection-message").textContent="Provider save not confirmed. Close and reopen the saved connection before retrying.";loaded=false;}
    }
    finally{if(intent.plan)intent.plan.finish();busy=false;render();updateFields();}
  });
  filter();
  refresh().catch(()=>{loaded=false;}).finally(()=>{render();updateFields();});
})();
