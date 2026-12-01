(() => {
  "use strict";
  const form = document.getElementById("agent-form");
  if (!form) return;
  const byId = id => document.getElementById(id);
  const select = byId("agent-select"), message = byId("agent-message");
  const fields = {agent_name:byId("agent-name"), language:byId("agent-language"), greeting:byId("agent-greeting"), instructions:byId("agent-instructions")};
  const save = form.querySelector('button[type="submit"]');
  const csrf = document.querySelector('meta[name="engage-csrf"]').content;
  let drafts = [], busy = false, loaded = false;
  function preview() {
    byId("preview-name").textContent = fields.agent_name.value || "New agent";
    byId("preview-greeting").textContent = fields.greeting.value || "Your greeting will appear here.";
  }
  function choose(name) {
    const item = drafts.find(d => d.name === name);
    form.reset();
    select.value = item ? item.name : "";
    if (item) Object.keys(fields).forEach(k => { fields[k].value = item[k] || ""; });
    preview();
  }
  function setBusy(value) {
    busy = value;
    save.disabled = value || !loaded || !csrf;
    select.disabled = value || !loaded;
    byId("agent-new").disabled = value || !loaded;
    Object.values(fields).forEach(field => { field.disabled = value || !loaded; });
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
    if (!response.ok) throw new Error("Request failed");
    const result = await response.json();
    if (result.exc || result.exception || !("message" in result)) throw new Error("Request failed");
    return result.message;
  }
  async function refresh(name="") {
    const result = await api("list_agents");
    if (!Array.isArray(result)) throw new Error("Invalid result");
    drafts = result;
    select.replaceChildren(new Option("New agent", ""));
    drafts.forEach(d => select.add(new Option(d.agent_name, d.name)));
    choose(name);
    loaded = true;
  }
  select.addEventListener("change", () => choose(select.value));
  byId("agent-new").addEventListener("click", () => choose(""));
  form.addEventListener("input", preview);
  form.addEventListener("submit", async e => {
    e.preventDefault();
    if (busy || !loaded || !csrf || !form.reportValidity()) return;
    const payload = Object.fromEntries(Object.entries(fields).map(([k,v]) => [k,v.value]));
    if (select.value) payload.name = select.value;
    setBusy(true);
    message.textContent = "Saving draft…";
    try {
      const draft = await api("save_agent", payload);
      if (!draft || !draft.name) throw new Error("Missing ID");
      message.textContent = "Draft saved. Live calling remains locked.";
      try { await refresh(draft.name); }
      catch (_) { loaded = false; message.textContent = "Draft saved. Reload the page to refresh the list."; }
    } catch (_) { message.textContent = "Save not confirmed. Reload and check the list before retrying."; loaded = false; }
    finally { setBusy(false); }
  });
  setBusy(true);
  refresh().then(() => { message.textContent = csrf ? "Ready for offline draft configuration." : "Session token unavailable. Reload the page."; })
    .catch(() => { message.textContent = "Agent module unavailable. Complete the targeted schema upgrade and reload."; })
    .finally(() => setBusy(false));
})();
