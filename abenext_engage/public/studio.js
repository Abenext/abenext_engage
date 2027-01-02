(() => {
  "use strict";
  const form = document.getElementById("agent-form");
  if (!form) return;
  const byId = id => document.getElementById(id);
  const select = byId("agent-select"), message = byId("agent-message");
  const setupPage=byId("voice-studio").dataset.agentView==="setup";
  const params=new URLSearchParams(window.location.search);
  let requestedName=setupPage?(params.get("name")||""):"",missingRequested=false;
  const setupUrl=name=>"/engage_agent_setup"+(name?"?"+new URLSearchParams({name}):"");
  if(!setupPage&&params.has("provider")){window.location.replace("/engage_agent_setup?"+params);return;}
  const fields = {agent_name:byId("agent-name"), language:byId("agent-language"), greeting:byId("agent-greeting"), instructions:byId("agent-instructions"), voice_country:byId("voice-country"), custom_country:byId("custom-country"), voice_provider:byId("voice-provider"), custom_provider:byId("custom-provider")};
  const connection = byId("agent-connection");
  let connections = [], connectionsLoaded = false;
  const ai=byId("agent-ai-provider");let aiRows=[],aiLoaded=false;
  function showAI(){const row=aiRows.find(r=>r.provider===ai.value);byId("agent-ai-model").textContent=row?.model||"Not configured";byId("agent-ai-voice").textContent=row?.voice||"Not configured";byId("agent-ai-status").textContent=row?.state||"Select a saved AI configuration.";byId("preview-ai-engine").textContent=ai.value||"Not selected";}
  ai.addEventListener("change",showAI);
  const save = form.querySelector('button[type="submit"]');
  const csrf = document.querySelector('meta[name="engage-csrf"]').content;
  let drafts = [], busy = false, loaded = false, deleteTarget = null;
  const providerOptions = Array.from(fields.voice_provider.options, option => option.value);
  const manualButtons = Array.from(document.querySelectorAll("[data-select-provider]"));
  function syncVoice(preferred=fields.voice_provider.value) {
    const country = fields.voice_country.value;
    fields.voice_provider.value = providerOptions.includes(preferred) ? preferred : "";
    const chosen = fields.voice_provider.value;
    byId("manual-empty").hidden = Boolean(chosen);
    document.querySelectorAll("[data-provider]").forEach(panel => { panel.hidden = panel.dataset.provider !== chosen; });
    const customCountry = country === "Other", customProvider = fields.voice_provider.value === "Other";
    byId("custom-country-wrap").hidden = !customCountry;
    byId("custom-provider-wrap").hidden = !customProvider;
    fields.custom_country.required = customCountry;
    fields.custom_provider.required = customProvider;
    if (!customCountry) fields.custom_country.value = "";
    if (!customProvider) fields.custom_provider.value = "";
  }
  function preview() {
    byId("preview-country").textContent = (fields.voice_country.value === "Other" ? fields.custom_country.value : fields.voice_country.value) || "Not selected";
    byId("preview-provider").textContent = (fields.voice_provider.value === "Other" ? fields.custom_provider.value : fields.voice_provider.value) || "Not selected";
    byId("preview-name").textContent = fields.agent_name.value || "New agent";
    byId("preview-greeting").textContent = fields.greeting.value || "Your greeting will appear here.";
  }
  function choose(name) {
    const item = drafts.find(d => d.name === name);
    form.reset();
    const linked = item?.provider_connection || "";
    if (linked && !Array.from(connection.options).some(o => o.value === linked)) connection.add(new Option("Linked draft (not in loaded list)", linked));
    connection.value = linked;
    select.value = item ? item.name : "";
    byId("agent-detail-title").textContent=item?.agent_name||"New Agent";
    byId("agent-detail-state").textContent=item?"Saved":"New";
    byId("agent-cancel").disabled=busy||!loaded;
    if(item?.ai_provider&&!Array.from(ai.options).some(o=>o.value===item.ai_provider))ai.add(new Option(item.ai_provider+" (configuration unavailable)",item.ai_provider));
    ai.value=item?.ai_provider||"";showAI();
    byId("agent-delete").disabled=busy||!loaded||!csrf||!item;
    if (item) Object.keys(fields).filter(k => k !== "voice_provider").forEach(k => { fields[k].value = item[k] || ""; });
    syncVoice(item ? item.voice_provider || "" : "");
    if (linked) applyConnection();
    preview();
  }
  function applyConnection() {
    const record = connections.find(row => row.name === connection.value);
    if (record) {
      fields.voice_country.value = record.voice_country || "";
      fields.custom_country.value = record.custom_country || "";
      fields.custom_provider.value = record.custom_provider || "";
      syncVoice(record.voice_provider || "");
    }
    preview();
  }
  function openEditor(name){
    if(busy||!loaded)return;
    window.location.assign(setupUrl(name));
  }
  function requestDelete(item){
    if(busy||!loaded||!csrf||!item)return;
    deleteTarget={name:item.name,modified:item.modified};
    byId("agent-delete-name").textContent=item.agent_name;
    byId("agent-delete-dialog").showModal();
  }
  function renderAgents(){
    const list=byId("agent-list-body");if(!list)return;
    list.replaceChildren();
    for(const row of drafts){
      const tr=document.createElement("tr");
      const name=document.createElement("td"),link=document.createElement("button");
      const open=()=>openEditor(row.name);
      link.type="button";link.className="engage-record-name";link.textContent=row.agent_name||"Unnamed agent";link.disabled=busy||!loaded;link.addEventListener("click",open);name.append(link);if(row.greeting)name.dataset.sub=row.greeting;tr.append(name);
      for(const value of [row.language,row.ai_provider,row.voice,row.custom_provider||row.voice_provider,row.calling?"On":"Off"]){const td=document.createElement("td");td.textContent=value||"—";tr.append(td);}
      const td=document.createElement("td"),edit=document.createElement("button");edit.type="button";edit.textContent="Edit";edit.className="studio-reset";edit.disabled=busy||!loaded;edit.addEventListener("click",open);const del=document.createElement("button");del.type="button";del.textContent="Delete";del.className="provider-delete";del.disabled=busy||!loaded||!csrf;del.addEventListener("click",()=>requestDelete(row));
      window.EngageNotice?.removable(del,async()=>{const r=await api("delete_agent",{name:row.name,expected_modified:row.modified,confirmation:"DELETE_AGENT_DRAFT"});return r?.deleted===true?"":r?.reason||"Not confirmed. Reload the page and check.";},async()=>{try{await refresh();}catch(_){loaded=false;}renderAgents();});td.append(edit,del);tr.append(td);list.append(tr);
    }
    if(!drafts.length){const tr=document.createElement("tr"),td=document.createElement("td");td.colSpan=7;td.textContent=loaded?"No saved agents.":"Agent list unavailable.";tr.append(td);list.append(tr);}
  }
  function setBusy(value) {
    busy = value;
    byId("agent-back-link")?.setAttribute("aria-disabled",String(value));
    save.disabled = value || !loaded || !csrf || !setupPage || missingRequested;
    select.disabled = value || !loaded;
    byId("agent-new").disabled = value || !loaded || !csrf;
    byId("agent-cancel").disabled = value || !loaded;
    byId("agent-delete").disabled=value||!loaded||!csrf||!select.value;
    Object.values(fields).forEach(field => { field.disabled = value || !loaded; });
    connection.disabled = value || !loaded || !connectionsLoaded;
    ai.disabled=value||!loaded||!aiLoaded;
    manualButtons.forEach(button => { button.disabled = value || !loaded || !csrf; });
    renderAgents();
  }
  async function api(method, data) {
    const options = {credentials:"same-origin", cache:"no-store", headers:{"Accept":"application/json"}};
    if (data) {
      options.method = "POST";
      options.headers["Content-Type"] = "application/json";
      options.headers["X-Frappe-CSRF-Token"] = csrf;
      options.body = JSON.stringify(data);
    }
    const response = await fetch("/api/method/abenext_engage.agent_api." + method, options);
    const result = await response.json();
    if (!response.ok) {const err=Error("Request failed");err.httpStatus=response.status;const allowed=["PermissionError","LinkExistsError","ValidationError","TimestampMismatchError","DoesNotExistError","CSRFTokenError"];if(allowed.includes(result.exc_type))err.safeType=result.exc_type;throw err;}
    if (result.exc || result.exception || !("message" in result)) throw new Error("Request failed");
    return result.message;
  }
  async function refresh(name="") {
    const result = await api("list_agents");
    if (!Array.isArray(result)) throw new Error("Invalid result");
    drafts = result;
    select.replaceChildren(new Option("New agent", ""));
    drafts.forEach(d => select.add(new Option(d.agent_name, d.name)));
    missingRequested=Boolean(name&&!drafts.some(d=>d.name===name));
    choose(name);
    loaded = true;
  }
  async function loadConnections() {
    try {
      const response = await fetch("/api/method/abenext_engage.provider_api.list_providers", {credentials:"same-origin",cache:"no-store",headers:{"Accept":"application/json"}});
      const result = await response.json();
      if (!response.ok || !Array.isArray(result.message?.rows) || result.exc || result.exception) throw Error("Unavailable");
      connections = result.message.rows;
      connection.replaceChildren(new Option("No linked connection", ""));
      connections.forEach(row => connection.add(new Option(row.connection_name + " — " + (row.custom_provider || row.voice_provider), row.name)));
      connectionsLoaded = true;
      byId("agent-connection-status").textContent = "" + (result.message.truncated ? " Showing latest 100 connections." : "");
    } catch (_) {
      byId("agent-connection-status").textContent = "Provider list unavailable. Existing links will be preserved.";
    }
  }
  connection.addEventListener("change", applyConnection);
  select.addEventListener("change", () => choose(select.value));
  byId("agent-back-link")?.addEventListener("click",e=>{if(busy)e.preventDefault();});
  byId("agent-new").addEventListener("click",()=>openEditor(""));
  byId("agent-cancel").addEventListener("click",()=>{if(!busy)window.location.assign("/engage_agents");});
  byId("agent-delete").addEventListener("click",()=>requestDelete(drafts.find(d=>d.name===select.value)));
  byId("agent-delete-dialog").addEventListener("close",()=>{deleteTarget=null;});
  byId("agent-delete-confirm").addEventListener("click",async()=>{const item=deleteTarget;if(busy||!loaded||!csrf||!item)return;deleteTarget=null;byId("agent-delete-dialog").close();setBusy(true);try{const result=await api("delete_agent",{name:item.name,expected_modified:item.modified,confirmation:"DELETE_AGENT_DRAFT"});if(result?.deleted===false){message.textContent=result.reason||"Deletion blocked.";window.EngageNotice?.report(message.textContent);return;}if(result?.deleted!==true||result.name!==item.name)throw Error("Unconfirmed");try{if(setupPage){window.location.assign("/engage_agents");return;}await refresh();message.textContent="Agent deleted successfully.";window.EngageNotice?.report(message.textContent,"success","Agent Deleted");}catch(_){loaded=false;message.textContent="Agent deleted. Reload to refresh the list.";window.EngageNotice?.report(message.textContent,"warning");}}catch(error){message.textContent="Deletion not confirmed"+(error.httpStatus?" (HTTP "+error.httpStatus+(error.safeType?" / "+error.safeType:"")+")":"")+". Reload and check before retrying.";window.EngageNotice?.report(message.textContent);}finally{setBusy(false);}});
  fields.voice_country.addEventListener("change", () => { if (connectionsLoaded) connection.value = ""; syncVoice(); preview(); });
  manualButtons.forEach(button => button.addEventListener("click", () => {
    if (busy || !loaded) return;
    if (connectionsLoaded) connection.value = "";
    if (button.dataset.directoryCountry) fields.voice_country.value = button.dataset.directoryCountry;
    syncVoice(button.dataset.selectProvider); preview();
    if (button.classList.contains("directory-choose")) {
      document.getElementById("agent-drafts").scrollIntoView({block:"start"});
      fields.voice_provider.focus({preventScroll:true});
    }
  }));
  fields.voice_provider.addEventListener("change", () => { if (connectionsLoaded) connection.value = ""; syncVoice(); preview(); });
  [fields.custom_country, fields.custom_provider].forEach(field => field.addEventListener("input", () => { if (connectionsLoaded) connection.value = ""; }));
  form.addEventListener("input", preview);
  form.addEventListener("submit", async e => {
    e.preventDefault();
    if (busy || !loaded || !csrf || !setupPage || missingRequested || !form.reportValidity()) return;
    const payload = Object.fromEntries(Object.entries(fields).map(([k,v]) => [k,v.value]));
    if (connectionsLoaded) payload.provider_connection = connection.value;
    if(aiLoaded)payload.ai_provider=ai.value;
    if (select.value) payload.name = select.value;
    setBusy(true);
    save.setAttribute("aria-busy","true");save.textContent="Saving…";
    message.textContent = "Saving draft…";
    try {
      const draft = await api("save_agent", payload);
      if (!draft || !draft.name) throw new Error("Missing ID");
      message.textContent = "Agent saved.";window.EngageNotice?.report(message.textContent,"success","Agent Saved");
      requestedName=draft.name;window.history.replaceState(null,"",setupUrl(draft.name));
      try { await refresh(draft.name); }
      catch (_) { loaded = false; message.textContent = "Draft saved. Reload the page to refresh the list."; }
    } catch (_) { message.textContent = "Save not confirmed. Reload and check the list before retrying."; loaded = false;window.EngageNotice?.report(message.textContent); }
    finally { save.removeAttribute("aria-busy");save.textContent="Save Agent";setBusy(false); }
  });
  setBusy(true);
  Promise.all([loadConnections(),api("configured_ai_providers").then(rows=>{if(!Array.isArray(rows))throw Error("Unavailable");aiRows=rows;ai.replaceChildren(new Option("No AI configuration",""));rows.forEach(r=>ai.add(new Option(r.provider,r.provider)));aiLoaded=true;}).catch(()=>{byId("agent-ai-status").textContent="AI configuration unavailable.";})]).then(() => refresh(requestedName)).then(() => {
    if(missingRequested){message.textContent="Saved agent not found in the loaded list. Return to AI Agents and refresh.";return;}
    const requested = params.get("provider"), country = params.get("country");
    if (setupPage && !requestedName && csrf && requested && providerOptions.includes(requested)) {
      if (Array.from(fields.voice_country.options).some(option => option.value === country)) fields.voice_country.value = country;
      connection.value = "";
      syncVoice(requested);
      preview();
      window.history.replaceState(null, "", setupUrl(""));
    }
    message.textContent = csrf ? (setupPage?"":"") : "Session token unavailable. Reload the page.";
  })
    .catch(() => { message.textContent = "Agent module unavailable. Complete the targeted schema upgrade and reload."; })
    .finally(() => setBusy(false));
})();
