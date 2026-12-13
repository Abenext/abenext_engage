(() => {
  "use strict";
  const root = document.getElementById("engage-guided-setup");
  if (!root) return;
  const button = root.querySelector("#guided-refresh");
  const set = (id, value) => { root.querySelector("#" + id).textContent = value; };
  async function refresh() {
    button.disabled = true;
    set("guided-status", "Checking system readiness…");
    for (const id of ["guided-system", "guided-license", "guided-calls"]) set(id, "Checking…");
    try {
      const response = await fetch("/api/method/abenext_engage.e6_api.readiness", {
        credentials: "same-origin", cache: "no-store", headers: {Accept: "application/json"}
      });
      if (!response.ok) throw Error("Readiness unavailable");
      const data = (await response.json()).message;
      const runtime = data.runtime_health || {};
      const media = data.media_health || {};
      const auth = data.authorization || {};
      const licence = data.licensing || {};
      set("guided-system", runtime.ready === true && media.service_reachable === true && media.version_match === true ?
        "Local runtime and media ready; HTTPS routing requires verification." : "Server administrator action required.");
      set("guided-license", licence.state === "active" ? "Active" : licence.state === "grace" ? "Grace period — review renewal" : "Licence requires attention.");
      set("guided-calls", auth.live_enabled === true && auth.dispatch_available === true && auth.stop_requested === false ?
        "Dispatch available; live acceptance not implied." : "Live dispatch not ready.");
      set("guided-status", "Readiness checked. Provider acceptance and billing are separate tests.");
    } catch (_) {
      for (const id of ["guided-system", "guided-license", "guided-calls"]) set(id, "Unverified");
      set("guided-status", "Could not verify readiness. Refresh after checking your connection.");
    } finally { button.disabled = false; }
  }
  button.addEventListener("click", refresh);
  refresh();
})();
