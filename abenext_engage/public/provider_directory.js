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
    save.disabled = busy || !loaded || !csrf || !selectedName || selectedName === "Skype";
  }
  function filter() {
    const matches = region.value ? options.filter(o => region.value === "ALL" || o.dataset.directoryRegion === region.value || o.dataset.directoryRegion === "GLOBAL") : [];
    provider.replaceChildren(new Option(region.value ? "Select voice provider" : "Select country first",""));
    matches.forEach(o => provider.add(new Option(o.textContent.trim(),o.value)));
    provider.disabled = !region.value;
    id("directory-open").disabled = true;
    id("provider-count").textContent = region.value ? matches.length + " of " + options.length + " directory entries" : "Select a country to see available directory options.";
  }
  function openSetup(name, row=null) {
    if (busy || !name) return;
    const panel = panels.find(p => p.dataset.directoryPanel === name);
    if (!panel) return;
    panels.forEach(p => { p.hidden = p !== panel; });
    editing = row;
    selectedName = name;
    form.reset();
    form.hidden = name === "Skype";
    fields.voice_country.value = countries[region.value] || "";
    if (row) Object.keys(fields).forEach(k => {fields[k].value = row[k] || "";});
    fields.voice_provider.value = name === "Other" ? "Manual / Custom Provider" : name;
    id("provider-form-title").textContent = row ? "Edit connection" : "New connection";
    id("connection-message").textContent = !loaded || !csrf ? "Draft storage unavailable. Manuals remain readable." : "";
    updateFields();
    if (!dialog.open) dialog.showModal();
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
    if (!response.ok || result.exc || result.exception || !("message" in result)) throw Error("Request failed");
    return result.message;
  }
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
      button.addEventListener("click",()=>openSetup(row.voice_provider,row));td.append(button);tr.append(td);list.append(tr);
    });
    if (!matches.length) {
      const tr=document.createElement("tr"),td=document.createElement("td");td.colSpan=6;td.textContent=loaded?"No matching saved connections.":"Saved connections unavailable.";tr.append(td);list.append(tr);
    }
    id("provider-list-status").textContent = loaded ? matches.length+" of "+rows.length+" saved drafts"+(truncated?" (latest 100 only)":"") : "Draft storage unavailable. Complete the targeted schema upgrade.";
  }
  async function refresh() {
    const result = await api("list_providers");
    if (!result || !Array.isArray(result.rows)) throw Error("Invalid response");
    rows=result.rows;truncated=Boolean(result.truncated);loaded=true;render();
  }
  id("provider-new").addEventListener("click",()=>{id("provider-new-section").hidden=false;region.value="";filter();region.focus();});
  id("provider-cancel-new").addEventListener("click",()=>{id("provider-new-section").hidden=true;region.value="";filter();id("provider-new").focus();});
  region.addEventListener("change",filter);
  provider.addEventListener("change",()=>{id("directory-open").disabled=!provider.value;openSetup(provider.value);});
  id("directory-open").addEventListener("click",()=>openSetup(provider.value));
  id("provider-list-search").addEventListener("input",render);
  fields.voice_country.addEventListener("change",updateFields);
  fields.connection_type.addEventListener("change",updateFields);
  dialog.addEventListener("cancel",e=>{if(busy)e.preventDefault();});
  dialog.addEventListener("submit",e=>{if(busy && e.target!==form)e.preventDefault();});
  form.addEventListener("submit",async e=>{
    e.preventDefault();
    if (busy||!loaded||!csrf||!form.reportValidity()||!selectedName||selectedName==="Skype")return;
    const payload=Object.fromEntries(Object.entries(fields).map(([k,v])=>[k,v.value]));
    payload.voice_provider=selectedName;
    if(editing){payload.name=editing.name;payload.expected_modified=editing.modified;}
    busy=true;updateFields();id("connection-message").textContent="Saving draft…";
    try {
      const result=await api("save_provider",payload);
      if(!result||!result.name)throw Error("Save unconfirmed");
      try {await refresh();dialog.close();id("provider-new-section").hidden=true;region.value="";filter();}
      catch(_){loaded=false;id("connection-message").textContent="Draft saved. Reload to refresh the list.";}
    }catch(_){loaded=false;id("connection-message").textContent="Save not confirmed. Reload and check the list before retrying.";}
    finally{busy=false;updateFields();}
  });
  filter();
  refresh().catch(()=>{loaded=false;render();}).finally(updateFields);
})();
