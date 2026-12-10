(() => {
  "use strict";
  const id=k=>document.getElementById(k),panel=id("twilio-account-panel"),dialog=id("provider-dialog");
  if(!panel||!dialog)return;
  const csrf=document.querySelector('meta[name="engage-csrf"]')?.content,form=id("twilio-account-form"),
    status=id("twilio-account-status"),summary=id("twilio-account-summary"),result=id("twilio-result"),
    verify=id("twilio-verify"),clear=id("twilio-clear");
  let row=null,enabled=false,configured=false,busy=false,generation=0;
  let feedbackTimer;
  let maskedSid="",revealSequence=0;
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
  function show(data){
    configured=data.configured===true;
    status.classList.remove("engage-verified");
    panel.dataset.processState=data.unavailable?"error":"pending";
    summary.textContent=data.unavailable?"Saved status unavailable":configured?"Account SID: "+data.account_sid+" · Auth Token: Stored · Calling Number: "+data.calling_number:"Account SID: Pending · Auth Token: Pending · Calling Number: Pending";
    maskedSid=configured?data.account_sid:"Enter Account SID";
    sidField.placeholder=maskedSid;
    id("twilio-token").placeholder=configured?"Stored — enter only to replace":"Enter Auth Token";
    id("twilio-number").placeholder=configured?data.calling_number:"+14155550123";
    status.textContent=data.unavailable?(data.reason||"Credential storage unavailable; review server configuration."):configured?"Credentials stored · Account access unverified":"Credentials not configured";
  }
  sidField.addEventListener("engage-credential-visibility",async e=>{
    const seq=++revealSequence,g=generation;
    sidField.placeholder=maskedSid||"Enter Account SID";
    if(!e.detail?.visible||!configured||!row||!enabled||!csrf||sidField.value)return;
    try{
      const d=await api("reveal_account_sid",{name:row.name},true);
      if(seq===revealSequence&&g===generation&&sidField.type==="text"&&!sidField.value&&/^AC[0-9a-fA-F]{32}$/.test(d?.account_sid||""))sidField.placeholder=d.account_sid;
    }catch(_){if(seq===revealSequence&&g===generation)feedback("Saved Account SID could not be displayed. Refresh the workspace.","warning",true);}
  });
  dialog.addEventListener("engage-provider-open",async e=>{
    const g=++generation,detail=e.detail||{};maskedSid="";revealSequence++;row=detail.row||null;enabled=false;configured=false;panel.dataset.processState="pending";
    if(!detail.preserveInputs)form.reset();
    summary.textContent="";feedback("");
    panel.hidden=!(detail.provider==="Twilio"&&detail.connectionType==="Voice API");
    id("twilio-sid").placeholder="Enter Account SID";
    id("twilio-token").placeholder="Enter Auth Token";
    id("twilio-number").placeholder="+14155550123";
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
  dialog.addEventListener("close",()=>{generation++;revealSequence++;maskedSid="";sidField.placeholder="Enter Account SID";form.reset();enabled=false;configured=false;panel.hidden=true;row=null;sync();});
  form.addEventListener("change",()=>{panel.dataset.processState="pending";sync();});
  form.addEventListener("input",()=>{panel.dataset.processState="pending";});
  dialog.addEventListener("submit",e=>{if(busy&&e.target.getAttribute("method")==="dialog")e.preventDefault();});
  async function mutate(method,data,after){
    if(busy||!enabled||!row||!csrf)return;
    const g=generation;busy=true;panel.dataset.processState="running";sync();feedback(method==="configure"?"Saving account configuration…":"Processing…","info",true);
    try{const response=await api(method,{name:row.name,...data},true);if(g===generation)after(response);}
    catch(error){if(g===generation){const code=Number.isInteger(error.httpStatus)?" (HTTP "+error.httpStatus+")":"";try{const current=await api("status",{name:row.name});if(g===generation)show(current);}catch(_){if(g===generation){configured=false;status.textContent="Saved status unavailable";summary.textContent="";}}if(g===generation){panel.dataset.processState="error";if(method==="verify"){feedback("");window.EngageNotice.report("Request not confirmed"+code+". Check the saved status before retrying.","error","Verification Failed");}else feedback("Request not confirmed"+code+". Check the saved status before retrying.","error",true);}}}
    finally{if(panel.dataset.processState==="running")panel.dataset.processState="pending";busy=false;if(g===generation)form.reset();sync();}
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
    const preserve=configured&&Object.values(values).every(value=>value==="");
    if(!preserve&&!form.reportValidity()){
      feedback("Enter all three account details and confirm authorization before saving.","error",true);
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
          show(data);feedback("Account configuration saved successfully. Credentials stored securely. Click Verify Account Access.","success",true);return true;
        }catch(_){
          if(g===generation){await reread(saved.name);if(g===generation)feedback("Provider details saved, but credential request not confirmed. Check saved status before retrying.","error",true);}
          return false;
        }
      },
      fail(){if(g===generation)feedback("Configuration save not confirmed. Check the saved provider list before retrying.","error",true);},
      finish(){busy=false;if(g===generation&&posted)form.reset();sync();}
    };
  });
  form.addEventListener("submit",e=>{e.preventDefault();if(!busy&&!id("connection-save").disabled)id("provider-form").requestSubmit(id("connection-save"));});
  verify.addEventListener("click",async()=>{if(!verify.disabled&&await window.EngageNotice.confirm("Authorize a read-only Twilio account request? No call will be placed."))mutate("verify",{confirmation:"AUTHORIZED_PROVIDER_ACCOUNT_READ"},data=>{const ok=data.state==="Account access verified";panel.dataset.processState=ok?"done":"error";status.textContent=ok?"Credentials stored · Account access verified":"Credentials stored · Account access unverified";status.classList.toggle("engage-verified",ok);feedback("",ok?"success":"error");window.EngageNotice.report(data.state+" · "+data.reason,ok?"success":"error",ok?"Account Verified":"Verification Failed");});});
  clear.addEventListener("click",async()=>{if(!clear.disabled&&await window.EngageNotice.confirm("Remove the stored Twilio credentials?"))mutate("clear",{confirmation:"REMOVE_TWILIO_ACCOUNT_CONFIGURATION"},data=>{show(data);feedback(data.configured===false?"Credentials removed.":"Credential removal not confirmed.",data.configured===false?"success":"error",true);});});
})();
