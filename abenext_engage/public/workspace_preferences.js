(() => {
  "use strict";
  const target=document.getElementById("engage-workspace-name");
  if(!target)return;
  fetch("/api/method/abenext_engage.e6_api.get_settings",{credentials:"same-origin",cache:"no-store",headers:{"Accept":"application/json"}})
    .then(async response=>{if(response.ok){const data=await response.json();if(typeof data.message?.workspace_name==="string")target.textContent=data.message.workspace_name+" /";}})
    .catch(()=>{});
})();
