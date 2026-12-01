(() => {
  "use strict";
  const byId = id => document.getElementById(id);
  const region = byId("provider-region-filter"), provider = byId("directory-provider-select");
  const source = byId("directory-provider-source"), dialog = byId("provider-dialog");
  const openButton = byId("directory-open"), count = byId("provider-count");
  if (!region || !provider || !source || !dialog || !openButton || !count) return;
  const options = Array.from(source.options);
  const panels = Array.from(dialog.querySelectorAll("[data-directory-panel]"));
  function filter() {
    const matches = region.value ? options.filter(option => region.value === "ALL" ||
      option.dataset.directoryRegion === region.value || option.dataset.directoryRegion === "GLOBAL") : [];
    provider.replaceChildren(new Option(region.value ? "Select voice provider" : "Select country first", ""));
    matches.forEach(option => provider.add(new Option(option.textContent.trim(), option.value)));
    provider.disabled = !region.value;
    openButton.disabled = true;
    count.textContent = region.value ? matches.length + " of " + options.length + " directory entries" :
      "Select a country to see available directory options.";
  }
  function openSetup() {
    const selected = provider.value;
    openButton.disabled = !selected;
    if (!selected || !region.value) return;
    const panel = panels.find(item => item.dataset.directoryPanel === selected);
    if (!panel) return;
    panels.forEach(item => { item.hidden = item !== panel; });
    const countries = {PK:"Pakistan", GB:"United Kingdom", US:"United States"};
    const choose = panel.querySelector("[data-select-provider]");
    if (choose) choose.dataset.directoryCountry = countries[region.value] || "";
    if (!dialog.open) dialog.showModal();
  }
  region.addEventListener("change", filter);
  provider.addEventListener("change", openSetup);
  openButton.addEventListener("click", openSetup);
  dialog.addEventListener("click", e => {
    if (e.target === dialog) dialog.close();
    const choose = e.target.closest(".directory-choose:not(:disabled)");
    if (choose) {
      const params = new URLSearchParams({provider:choose.dataset.selectProvider});
      if (choose.dataset.directoryCountry) params.set("country", choose.dataset.directoryCountry);
      dialog.close();
      window.location.assign("/engage_agents?" + params.toString());
    }
  });
  filter();
})();
