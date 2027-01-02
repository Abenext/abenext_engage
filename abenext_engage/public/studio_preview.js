(() => {
  "use strict";
  const select = document.getElementById("studio-agent");
  if (!select) return;
  const byId = id => document.getElementById(id);
  let drafts = [];
  function preview() {
    if(select.value)byId("studio-status").textContent="";
    const item = drafts.find(d => d.name === select.value);
    byId("studio-name").textContent = item?.agent_name || "No agent selected";
    byId("studio-greeting").textContent = item?.greeting || "Choose an agent to review its greeting.";
    byId("studio-language").textContent = item?.language || "—";
    byId("studio-ai-provider").textContent=item?.ai_provider||"Not selected";
    byId("studio-ai-model").textContent=item?.ai_model||"Not configured";
    byId("studio-ai-voice").textContent=item?.ai_voice||"Not configured";
    byId("studio-provider").textContent = (item?.voice_provider === "Other" ? item.custom_provider : item?.voice_provider) || "Not selected";
  }
  select.addEventListener("change", preview);
  fetch("/api/method/abenext_engage.agent_api.list_agents", {credentials:"same-origin",cache:"no-store",headers:{"Accept":"application/json"}})
    .then(async response => {
      if (!response.ok) throw new Error("Request failed");
      const result = await response.json();
      if (!Array.isArray(result.message) || result.exc || result.exception) throw new Error("Invalid result");
      drafts = result.message;
      select.replaceChildren(new Option("Select agent", ""));
      drafts.forEach(d => {const option=new Option(d.agent_name,d.name);option.dataset.modified=String(d.modified||"");select.add(option);});
      select.disabled = !drafts.length;
      byId("studio-status").textContent = drafts.length ? "Choose an agent to begin." : "No agents yet. Create one in AI Agents.";
    }).catch(() => {
      select.replaceChildren(new Option("Unavailable",""));
      byId("studio-status").textContent = "Agent drafts unavailable. Verify the schema and application workers.";
    });
})();
