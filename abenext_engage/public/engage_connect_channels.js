(() => {
  "use strict";
  const root = document.getElementById("engage-connect-channels");
  if (!root) return;
  const customer = root.querySelector("#connect-customer");
  const company = root.querySelector("#connect-company");
  const channel = root.querySelector("#connect-channel");
  const status = root.querySelector("#connect-channel-status");
  let generation = 0, rows = [];
  function fill(el, items, placeholder) {
    el.replaceChildren(new Option(placeholder, ""));
    items.forEach(row => el.add(new Option(row.label, row.name)));
    el.disabled = items.length === 0;
  }
  async function request(method, args = {}) {
    const qs = new URLSearchParams(args);
    const response = await fetch("/api/method/abenext_engage.connect_bridge." + method + "?" + qs,
      {credentials: "same-origin", cache: "no-store", headers: {"Accept": "application/json"}});
    if (!response.ok) throw new Error("Request failed");
    return (await response.json()).message;
  }
  function clearChannels() {
    rows = [];
    fill(channel, [], "Select shared channel");
  }
  customer.addEventListener("change", async () => {
    const id = ++generation;
    fill(company, [], "Select company");
    clearChannels();
    if (!customer.value) { status.textContent = "Select a customer."; return; }
    status.textContent = "Loading companies…";
    try {
      const result = await request("companies", {customer: customer.value});
      if (id !== generation) return;
      fill(company, result, "Select company");
      status.textContent = result.length ? "Select a company." : "No active companies.";
    } catch (_) { if (id === generation) status.textContent = "Connect company lookup unavailable."; }
  });
  company.addEventListener("change", async () => {
    const id = ++generation;
    clearChannels();
    if (!company.value) { status.textContent = "Select a company."; return; }
    status.textContent = "Loading shared channels…";
    try {
      const result = await request("channels", {company_scope: company.value});
      if (id !== generation) return;
      rows = result.channels || [];
      fill(channel, rows.map(r => ({name: r.name, label: r.provider + " — " + r.identity})), "Select shared channel");
      status.textContent = rows.length ? "Select a shared channel. Discovery only; dispatch unavailable." : "No shared channels found.";
    } catch (_) { if (id === generation) status.textContent = "Connect channel lookup unavailable."; }
  });
  channel.addEventListener("change", () => {
    const selected = rows.find(r => r.name === channel.value);
    status.textContent = selected ? selected.provider + " — " + selected.identity +
      ". Selection is for review only. Voice, WhatsApp and email dispatch are not enabled by this bridge." : "Select a shared channel.";
  });
  request("customers").then(result => {
    fill(customer, result, "Select customer");
    status.textContent = result.length ? "Select a customer to view its shared channels." : "No active Connect customers or Connect is not installed.";
  }).catch(() => { status.textContent = "Connect discovery unavailable."; });
})();
