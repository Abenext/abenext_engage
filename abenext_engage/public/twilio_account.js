(() => {
  "use strict";
  const id=k=>document.getElementById(k),panel=id("twilio-account-panel"),dialog=id("provider-dialog");
  if(!panel||!dialog)return;
  const csrf=document.querySelector('meta[name="engage-csrf"]')?.content,form=id("twilio-account-form"),
    status=id("twilio-account-status"),summary=id("twilio-account-summary"),result=id("twilio-result"),
    verify=id("twilio-verify"),clear=id("twilio-clear");
  let row=null,enabled=false,configured=false,busy=false,generation=0;
  let feedbackTimer;
  const sidField=id("twilio-sid");
  function feedback(message,kind="info",reveal=false){
    window.clearTimeout(feedbackTimer);
    result.dataset.kind=kind;
    result.textContent=message;
    if(reveal&&message&&dialog.open){
      const actions=verify.closest(".studio-buttons");
      if(actions)actions.after(result);
      if(kind==="success")feedbackTimer=window.setTimeout(()=>{result.textContent="";},6500);
    }
  }
  function sync(){
    form.hidden=panel.hidden;
    verify.disabled=!enabled||!configured||busy||!csrf;
    clear.disabled=verify.disabled;
    Array.from(form.elements).forEach(el=>{el.disabled=busy||!enabled;});
  }
  async function api(method,data={},post=false){
    let path="/api/method/abenext_engage.twilio_setup_api."+method;
    const opts={credentials:"same-origin",cache:"no-store",headers:{"Accept":"application/json"}};
    if(post){opts.method="POST";opts.headers["Content-Type"]="application/json";opts.headers["X-Frappe-CSRF-Token"]=csrf;opts.body=JSON.stringify(data);}
    else if(Object.keys(data).length)path+="?"+new URLSearchParams(data);
    const response=await fetch(path,opts),payload=await response.json();
    if(!response.ok||payload.exc||payload.exception||!("message" in payload)){const error=Error("Unavailable");error.httpStatus=response.status;throw error;}
    return payload.message;
  }
  let saved=null;
  const badge=document.querySelector('[data-directory-panel="Twilio"] .status-pill');
  const paintToken=window.EngageStoredSecret.bind(id("twilio-token"),{kind:"twilio",name:()=>row?.name,stored:()=>configured,empty:"Enter Auth Token"});
  // Saved values stay visible; the token is shown as dots.
  function fill(){
    if(saved){if(!sidField.value)sidField.value=saved.sid;if(!id("twilio-number").value)id("twilio-number").value=saved.number;}
    id("twilio-token").required=!saved;paintToken();
  }
  function show(data){
    configured=data.configured===true;
    saved=configured?{sid:data.account_sid,number:data.calling_number}:null;
    status.classList.toggle("engage-verified",configured);
    panel.dataset.processState=data.unavailable?"error":configured?"done":"pending";
    summary.textContent=data.unavailable?"Saved status unavailable":configured?(data.verified?"Last verified: "+data.verified_at+" UTC":"Saved. Verify Account Access checks the account with Twilio."):"No account saved yet.";
    status.textContent=data.unavailable?(data.reason||"Credential storage unavailable; review server configuration."):configured?(data.verified?"Account saved and verified":"Account saved"):"Enter your Twilio account details";
    if(badge)badge.textContent=configured?(data.verified?"Verified":"Saved"):"Not connected";
    fill();
  }
  dialog.addEventListener("engage-provider-open",async e=>{
    const g=++generation,detail=e.detail||{};saved=null;row=detail.row||null;enabled=false;configured=false;panel.dataset.processState="pending";
    if(!detail.preserveInputs)form.reset();
    summary.textContent="";feedback("");
    panel.hidden=!(detail.provider==="Twilio"&&detail.connectionType==="Voice API");
    fill();
    sync();if(panel.hidden)return;
    status.textContent="Checking account configuration…";
    try{
      const capability=await api("capability");if(g!==generation)return;
      enabled=capability.enabled===true&&window.isSecureContext;
      if(!enabled){status.textContent="Account setup requires administrator site authorization and HTTPS.";return;}
      if(typeof capability.encryption_key_format_valid!=="boolean"){enabled=false;status.textContent="Application server update required. Ask the administrator to reload the web workers.";return;}
      if(capability.encryption_key_format_valid!==true){enabled=false;status.textContent="Secure installation setup is incomplete. Open Setup & Readiness or contact the administrator.";return;}
      if(!row||row.connection_type!=="Voice API"){status.textContent="Enter authorized account details and click Save Configuration once.";return;}
      const data=await api("status",{name:row.name});if(g===generation)show(data);
    }catch(_){if(g===generation){enabled=false;status.textContent="Account setup unavailable. Verify application workers.";}}
    finally{if(g===generation)sync();}
  });
  dialog.addEventListener("cancel",e=>{if(busy)e.preventDefault();});
  dialog.addEventListener("close",()=>{generation++;saved=null;form.reset();enabled=false;configured=false;fill();panel.hidden=true;row=null;sync();});
  form.addEventListener("change",()=>{panel.dataset.processState="pending";sync();});
  form.addEventListener("input",()=>{panel.dataset.processState="pending";});
  dialog.addEventListener("submit",e=>{if(busy&&e.target.getAttribute("method")==="dialog")e.preventDefault();});
  async function mutate(method,data,after){
    if(busy||!enabled||!row||!csrf)return;
    const g=generation;busy=true;panel.dataset.processState="running";sync();feedback(method==="configure"?"Saving account configuration…":"Processing…","info",true);
    try{const response=await api(method,{name:row.name,...data},true);if(g===generation)after(response);}
    catch(error){if(g===generation){const code=Number.isInteger(error.httpStatus)?" (HTTP "+error.httpStatus+")":"";try{const current=await api("status",{name:row.name});if(g===generation)show(current);}catch(_){if(g===generation){configured=false;status.textContent="Saved status unavailable";summary.textContent="";}}if(g===generation){panel.dataset.processState="error";if(method==="verify"){feedback("");window.EngageNotice.report("Request not confirmed"+code+". Check the saved status before retrying.","error","Verification Failed");}else feedback("Request not confirmed"+code+". Check the saved status before retrying.","error",true);}}}
    finally{if(panel.dataset.processState==="running")panel.dataset.processState="pending";busy=false;if(g===generation){form.reset();fill();}sync();}
  }
  // One action, two existing protected APIs; no cross-store atomicity claim.
  dialog.addEventListener("engage-account-save-plan",e=>{
    if(panel.hidden)return;
    const intent=e.detail;
    intent.handled=true;
    if(panel.hidden||busy||!enabled||!csrf){
      feedback("Account configuration is not ready. Check the status above.","error",true);
      return;
    }
    const values={account_sid:id("twilio-sid").value,auth_token:id("twilio-token").value,
      calling_number:id("twilio-number").value};
    const preserve=configured&&!!saved&&values.auth_token===""&&["",saved.sid].includes(values.account_sid)&&["",saved.number].includes(values.calling_number);
    if(!preserve&&!form.reportValidity()){
      feedback("Enter the account details and confirm authorization before saving.","error",true);
      return;
    }
    const g=generation;
    busy=true;sync();feedback("Saving configuration…","info",true);
    let posted=false;
    async function reread(name){
      try{const current=await api("status",{name});if(g===generation)show(current);}
      catch(_){if(g===generation){configured=false;status.textContent="Saved status unavailable";summary.textContent="";}}
    }
    intent.plan={
      async apply(saved){
        if(g!==generation)return false;
        row=saved;
        try{
          let data;
          if(preserve){
            data=await api("status",{name:saved.name});
            if(g!==generation)return false;
            if(data.configured!==true){show(data);feedback("Provider details saved, but existing credential status could not be confirmed.","error",true);return false;}
          }else{
            posted=true;
            data=await api("configure",{name:saved.name,...values,confirmation:"AUTHORIZE_TWILIO_ACCOUNT_CONFIGURATION"},true);
            if(g!==generation)return false;
            if(!(data.saved===true&&data.configured===true)){
              await reread(saved.name);
              if(g===generation)feedback("Provider details saved. "+(data.reason||"Credential save not confirmed.")+" Check status and retry here.","error",true);
              return false;
            }
          }
          show(data);feedback("Account configuration saved successfully.","success",true);return true;
        }catch(_){
          if(g===generation){await reread(saved.name);if(g===generation)feedback("Provider details saved, but credential request not confirmed. Check saved status before retrying.","error",true);}
          return false;
        }
      },
      fail(){if(g===generation)feedback("Configuration save not confirmed. Check the saved provider list before retrying.","error",true);},
      finish(){busy=false;if(g===generation&&posted){form.reset();fill();}sync();}
    };
  });
  form.addEventListener("submit",e=>{e.preventDefault();if(!busy&&!id("connection-save").disabled)id("provider-form").requestSubmit(id("connection-save"));});
  verify.addEventListener("click",async()=>{if(!verify.disabled&&await window.EngageNotice.confirm("Authorize a read-only Twilio account request? No call will be placed."))mutate("verify",{confirmation:"AUTHORIZED_PROVIDER_ACCOUNT_READ"},data=>{const ok=data.state==="Account access verified";panel.dataset.processState=ok?"done":"error";status.textContent=ok?"Account saved and verified":"Account saved, but Twilio did not confirm it";status.classList.toggle("engage-verified",ok);if(badge)badge.textContent=ok?"Verified":"Check account";feedback("",ok?"success":"error");window.EngageNotice.report(data.state+" · "+data.reason,ok?"success":"error",ok?"Account Verified":"Verification Failed");});});
  clear.addEventListener("click",async()=>{if(!clear.disabled&&await window.EngageNotice.confirm("Remove the stored Twilio credentials?"))mutate("clear",{confirmation:"REMOVE_TWILIO_ACCOUNT_CONFIGURATION"},data=>{show(data);feedback(data.configured===false?"Credentials removed.":"Credential removal not confirmed.",data.configured===false?"success":"error",true);});});
})();
