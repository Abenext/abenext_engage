(() => {
  "use strict";
  const region = document.getElementById("provider-region-filter");
  const search = document.getElementById("provider-search");
  if (!region || !search) return;
  const cards = Array.from(document.querySelectorAll("[data-directory-region]"));
  function filter() {
    const query = search.value.trim().toLowerCase();
    let count = 0;
    cards.forEach(card => {
      const matchesRegion = region.value === "ALL" || card.dataset.directoryRegion === region.value || card.dataset.directoryRegion === "GLOBAL";
      card.hidden = !(matchesRegion && card.dataset.directoryName.toLowerCase().includes(query));
      if (!card.hidden) count++;
    });
    document.getElementById("provider-count").textContent = count + " of " + cards.length + " directory entries";
    document.getElementById("provider-empty").hidden = count > 0;
  }
  region.addEventListener("change", filter);
  search.addEventListener("input", filter);
  filter();
})();
