(() => {
  "use strict";
  const id=key=>document.getElementById(key), status=id("e6-status");
  const csrf=document.querySelector('meta[name="engage-csrf"]')?.content;
  async function api(method,payload){
    const opts={credentials:"same-origin",cache:"no-store",headers:{"Accept":"application/json"}};
    if(payload){opts.method="POST";opts.headers["Content-Type"]="application/json";opts.headers["X-Frappe-CSRF-Token"]=csrf;opts.body=JSON.stringify(payload);}
    const response=await fetch("/api/method/abenext_engage.e6_api."+method,opts),result=await response.json();
    if(!response.ok||result.exc||result.exception||!("message" in result))throw Error("Request failed");
    return result.message;
  }
  if(id("engage-licensing")){
    const form=id("v2-activate-form"),code=id("v2-activation-code"),activate=id("v2-activate"),refresh=id("v2-refresh"),msg=id("v2-license-status");
    let busy=false,loaded=false,activated=false;
    function sync(){code.disabled=activate.disabled=busy||!loaded||activated||!csrf;refresh.disabled=busy||!loaded||!csrf;}
    async function licence(method,body){
      const opts={credentials:"same-origin",cache:"no-store",redirect:"error",headers:{"Accept":"application/json"}};
      if(body){opts.method="POST";opts.headers["Content-Type"]="application/json";opts.headers["X-Frappe-CSRF-Token"]=csrf;opts.body=JSON.stringify(body);}
      const r=await fetch("/api/method/abenext_engage.engage_license_api."+method,opts),d=await r.json();
      if(!r.ok||!d.message)throw Error("Request not confirmed");
      return d.message;
    }
    function render(d){
      activated=d.activated===true;
      const state={active:"Active",grace:"Grace period",read_only:"Read-only"}[d.state]||"Not verified";
      id("v2-license-state").textContent=id("v2-entitlement").textContent=state;
      id("v2-license-reason").textContent=(d.reason||"").replaceAll("_"," ");
      id("v2-plan").textContent=d.plan||"—";
      id("v2-paid-through").textContent=d.paid_through?"Paid through "+d.paid_through+(d.renew_reminder?" · Renew by "+d.grace_until:""):"";
      id("v2-meters").textContent=Object.entries(d.meters||{}).map(([k,v])=>k+": "+v.remaining+" remaining").join(" · ")||"—";
      id("v2-access").textContent=["active","grace"].includes(d.state)?"Enabled by entitlement":"Read-only";
      msg.textContent=d.reactivation_required?"The licence key saved on this site is missing. Ask Abenext for a new activation code and enter it here."
        :d.activated&&d.activation_pending?"Activation is not complete. Select Check License."
        :d.activation_pending?"The last activation was not confirmed. Try the code again, or ask Abenext for a new one.":d.renew_reminder?"Renew your subscription before grace ends.":d.needs_refresh?"Licence refresh due.":"Stored licence checked.";
      loaded=true;window.dispatchEvent(new Event("engage-license-v2-updated"));
    }
    async function load(){render(await licence("v2_status"));}
    async function run(fn){if(busy)return;busy=true;sync();try{await fn();}catch(_){msg.textContent="Request not confirmed. Check licence before retrying.";}finally{busy=false;sync();}}
    form.addEventListener("submit",e=>{e.preventDefault();if(activate.disabled)return;run(async()=>{try{const d=await licence("v2_activate",{activation_code:code.value.trim()});if(!d.ok){msg.textContent=d.reason||"Activation not confirmed.";return;}await load();}finally{code.value="";}});});
    refresh.addEventListener("click",()=>run(async()=>render(await licence("v2_refresh",{}))));
    run(load);return;
  }
  const form=id("e6-form");
  if(form){
    const fields={workspace_name:id("e6-name"),default_language:id("e6-language"),default_timezone:id("e6-timezone"),company_name:id("e6-company-name"),company_website:id("e6-company-website"),company_country:id("e6-company-country"),support_email:id("e6-support-email")};
    let ready=false,busy=false;
    function fill(data){Object.keys(fields).forEach(k=>{fields[k].value=data[k]??"";});}
    function sync(){Object.values(fields).forEach(f=>f.disabled=!ready||busy||!csrf);id("e6-save").disabled=!ready||busy||!csrf;}
    api("get_settings").then(data=>{fill(data);ready=true;status.textContent="Preferences loaded.";}).catch(()=>{status.textContent="Settings unavailable. Verify schema and workers.";}).finally(sync);
    form.addEventListener("submit",async e=>{
      e.preventDefault();if(!ready||busy||!csrf||!form.reportValidity())return;
      const values=Object.fromEntries(Object.entries(fields).map(([k,v])=>[k,v.value]));
      busy=true;id("e6-save").setAttribute("aria-busy","true");sync();status.textContent="Saving preferences…";
      try{const result=await api("save_settings",{values});fill(result);status.textContent="Preferences saved.";}
      catch(_){ready=false;status.textContent="Save not confirmed. Reload and check preferences.";}
      finally{id("e6-save").removeAttribute("aria-busy");busy=false;sync();}
    });return;
  }
  if(!id("e6-readiness"))return;
  const preview=id("e6-preview-setup");
  let previewReady=false;
  let supportReport=null,releaseInfo=null;
  const pageVersion=document.querySelector('meta[name="engage-version"]')?.content||"";
  const pageRevision=document.querySelector('meta[name="engage-asset-revision"]')?.content||"";
  const updateStatus=id("e6-update-status"),updateCheck=id("e6-update-check");
  function refreshWorkspace(){
    const target=new URL(window.location.href);
    target.searchParams.set("_engage_refresh",Date.now().toString());
    window.location.replace(target.href);
  }
  id("e6-update-refresh").addEventListener("click",refreshWorkspace);
  function versionCheck(data){
    const match=!!pageVersion&&!!pageRevision&&pageVersion===data.version&&pageRevision===data.asset_revision;
    id("e6-installed-version").textContent=data.version||"Unknown";
    id("e6-update-match").textContent=match?"Up to date":"Refresh required";
    id("e6-update-match").dataset.match=String(match);
    id("e6-update-match").dataset.tone=match?"success":"warning";
    supportReport={version:data.version,asset_revision:data.asset_revision,browser_version:pageVersion,
      browser_revision:pageRevision,browser_server_match:match,
      runtime_ready:data.runtime_health?.ready===true,encryption_valid:data.installation?.encryption_key_format_valid===true,
      media_reachable:data.media_health?.service_reachable===true,media_version_match:data.media_health?.version_match===true,
      live_authorized:data.authorization?.live_enabled===true,license_grant_active:data.authorization?.central_grant_active===true,
      schema_checks:data.schemas.filter(x=>x.installed&&x.empty_permissions).length,schema_total:data.schemas.length};
    id("e6-update-report").disabled=false;
    if(!match){
      updateStatus.textContent="Browser and server versions differ. Refreshing the workspace once.";
      try{
        const marker="engage-refresh:"+pageVersion+":"+pageRevision+":"+data.version+":"+data.asset_revision;
        if(sessionStorage.getItem(marker)!=="1"){sessionStorage.setItem(marker,"1");refreshWorkspace();}
        else updateStatus.textContent="Mismatch persists. Copy Support Report and contact the server administrator.";
      }catch(_){updateStatus.textContent="Version mismatch. Use Refresh Workspace, then contact the server administrator if it persists.";}
    }
  }
  updateCheck.addEventListener("click",async()=>{
    updateCheck.disabled=true;updateCheck.setAttribute("aria-busy","true");
    id("e6-update-state").textContent="Checking…";
    id("e6-update-state").dataset.tone="neutral";
    try{
      const result=await api("check_updates");releaseInfo=result;
      id("e6-latest-release").textContent=result.latest_version||"—";
      const states={update_available:"Update available",current:"Latest published version",development_ahead:"Development version",no_release:"No published release",unavailable:"Check unavailable"};
      id("e6-update-state").textContent=states[result.state]||"Not verified";
      id("e6-update-state").dataset.tone=result.state==="current"?"success":result.state==="unavailable"?"error":["update_available","development_ahead","no_release"].includes(result.state)?"warning":"neutral";
      updateStatus.textContent=result.state==="update_available"?"Published update available. Server administrator approval and maintenance are required.":result.state==="no_release"?"No stable release is published. Development code is not a customer update.":result.state==="development_ahead"?"This installation is newer than the published release; do not downgrade.":result.state==="current"?"Installed version matches the latest published version.":"Release check failed. Retry later or contact the server administrator.";
    }catch(_){id("e6-update-state").textContent="Check unavailable";id("e6-update-state").dataset.tone="error";updateStatus.textContent="Update check unavailable. No software was changed.";}
    finally{updateCheck.disabled=false;updateCheck.removeAttribute("aria-busy");}
  });
  id("e6-update-report").addEventListener("click",async()=>{
    if(!supportReport)return;
    const safe={...supportReport,published_release:releaseInfo?.latest_version||null,release_status:releaseInfo?.state||"not_checked"};
    try{await navigator.clipboard.writeText(JSON.stringify(safe,null,2));updateStatus.textContent="Support report copied. Share it with your server administrator.";}
    catch(_){updateStatus.textContent="Clipboard unavailable. Share the visible status with your server administrator.";}
  });
  function health(key,state,label,next){
    id("e6-"+key+"-card").dataset.state=state;
    id("e6-"+key+"-state").textContent=label;
    id("e6-"+key+"-next").textContent=next;
  }
  async function refresh(){
    if(preview)preview.disabled=true;
    for(const k of ["runtime","media","authorization","license"])health(k,"checking","Checking…","Checking current server status.");
    id("e6-refresh").disabled=true;id("e6-refresh").setAttribute("aria-busy","true");status.textContent="Checking installed schema and runtime…";id("e6-rows").replaceChildren();
    try{
      const data=await api("readiness");
      if(!Array.isArray(data?.schemas))throw Error("Invalid result");
      versionCheck(data);
      id("e6-encryption-state").textContent=data.installation?.encryption_key_format_valid===true?"Encryption configuration: available (key format valid).":"Encryption configuration: administrator attention required. Credentials cannot be saved until secure setup is complete.";
      let passed=0;
      data.schemas.forEach(item=>{
        const tr=document.createElement("tr");
        [item.doctype,item.installed?"Yes":"Missing",item.empty_permissions?"Yes":"Not verified"].forEach(value=>{const td=document.createElement("td");td.textContent=value;tr.append(td);});
        if(item.installed&&item.empty_permissions)passed++;
        id("e6-rows").append(tr);
      });
      const phaseRows=id("e6-phase-rows");phaseRows.replaceChildren();
      (data.phase_checks||[]).forEach(item=>{const tr=document.createElement("tr");[item.title,item.developed,item.remaining].forEach(value=>{const td=document.createElement("td");td.textContent=value;tr.append(td);});phaseRows.append(tr);});
      const matrix=id("e6-milestone-rows");matrix.replaceChildren();
      (data.milestones||[]).forEach(item=>{const tr=document.createElement("tr"),name=document.createElement("td"),test=document.createElement("td"),gate=document.createElement("td"),link=document.createElement("a");name.textContent=item.number+". "+item.title;link.href="/"+item.route;link.className="manual-link";link.textContent=item.test;test.append(link);gate.textContent=item.remaining;tr.append(name,test,gate);matrix.append(tr);});
      previewReady=data.preview_configured===true;
      if(preview){preview.textContent=previewReady?"Provider Setup Enabled":"Enable Provider & AI Setup";preview.disabled=previewReady||!csrf||data.installation?.encryption_key_format_valid!==true;}
      const runtime=data.runtime_health||{},media=data.media_health||{},auth=data.authorization||{},license=data.licensing||{};
      status.textContent=passed+" of "+data.schemas.length+" schema checks passed · "+data.route_count+" declared routes · v"+data.version;
      health("runtime",runtime.ready===true?"ready":"attention",runtime.ready===true?"Ready":runtime.version_match===false?"Version mismatch":"Setup required",runtime.ready===true?"No action required. Packages verified.":"Server administrator: check private runtime and dependencies.");
      health("media",media.service_reachable&&media.version_match?"ready":"attention",media.service_reachable?(media.version_match?"Connected":"Version mismatch"):"Not connected",media.service_reachable&&media.version_match?"Service reachable. Calling requires separate authorization.":media.service_reachable?"Server administrator: restart the matching media service.":media.deployment_plan_prepared?"Deployment plan prepared. Server administrator must install and verify the service.":"Server administrator: prepare the media service.");
      health("authorization",auth.stop_requested?"attention":auth.live_enabled?"ready":"locked",auth.stop_requested?"Stopped":auth.live_enabled?"Authorized":"Locked",auth.live_enabled&&!auth.stop_requested?(auth.dispatch_available?"Dispatch available.":"Dispatch not available."):"Review license and call permissions in Voice Studio.");
      health("license",["active","grace"].includes(license.state)?"ready":"attention",({active:"Active",grace:"Grace period",read_only:"Read-only"})[license.state]||"Not verified","Open Licensing to activate or refresh the subscription.");
    }catch(_){supportReport=null;id("e6-update-report").disabled=true;id("e6-update-match").textContent="Not verified";delete id("e6-update-match").dataset.match;id("e6-update-match").dataset.tone="neutral";status.textContent="Checks unavailable. No readiness result verified.";for(const k of ["runtime","media","authorization","license"])health(k,"unknown","Not verified","Refresh checks before continuing.");}
    finally{id("e6-refresh").disabled=false;id("e6-refresh").removeAttribute("aria-busy");}
  }
  preview?.addEventListener("click",async()=>{
    if(preview.disabled||previewReady||!csrf)return;
    if(!await window.EngageNotice.confirm("Enable encrypted provider settings and consent-based AI previews? This does not start calls or activate a license."))return;
    preview.disabled=true;status.textContent="Saving setup permissions…";
    try{
      const result=await api("configure_preview",{confirmation:"AUTHORIZED_ENGAGE_CLIENT_PREVIEW"});
      if(result?.preview_configured!==true)throw Error("Setup not confirmed");
      await refresh();
    }catch(_){status.textContent="Setup not confirmed. Refresh before retrying.";}
  });
  id("e6-refresh").addEventListener("click",refresh);refresh();updateCheck.click();
})();
