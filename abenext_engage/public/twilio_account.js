(() => {
  "use strict";
  const id=k=>document.getElementById(k),panel=id("twilio-account-panel"),dialog=id("provider-dialog");
  if(!panel||!dialog)return;
  const csrf=document.querySelector('meta[name="engage-csrf"]')?.content,form=id("twilio-account-form"),
    status=id("twilio-account-status"),summary=id("twilio-account-summary"),result=id("twilio-result"),
    save=id("twilio-save"),verify=id("twilio-verify"),clear=id("twilio-clear");
  let row=null,enabled=false,configured=false,busy=false,generation=0;
  function feedback(message,kind="info",reveal=false){
    result.dataset.kind=kind;
    result.textContent=message;
    if(reveal&&message&&dialog.open)result.scrollIntoView({block:"nearest",inline:"nearest"});
  }
  function sync(){
    form.hidden=panel.hidden;
    save.disabled=!enabled||!row||busy||!csrf||!id("twilio-consent").checked;
    verify.disabled=!enabled||!configured||busy||!csrf;
    clear.disabled=verify.disabled;
    Array.from(form.elements).forEach(el=>{if(el!==save)el.disabled=busy||!enabled;});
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
    summary.textContent=data.unavailable?"Saved status unavailable":configured?"Account SID: "+data.account_sid+" · Auth Token: Stored · Calling Number: "+data.calling_number:"Account SID: Pending · Auth Token: Pending · Calling Number: Pending";
    id("twilio-sid").placeholder=configured?data.account_sid:"Enter Account SID";
    id("twilio-token").placeholder=configured?"Stored — enter only to replace":"Enter Auth Token";
    id("twilio-number").placeholder=configured?data.calling_number:"+14155550123";
    status.textContent=data.unavailable?(data.reason||"Credential storage unavailable; review server configuration."):configured?"Credentials stored · Account access unverified":"Credentials not configured";
  }
  dialog.addEventListener("engage-provider-open",async e=>{
    const g=++generation,detail=e.detail||{};row=detail.row||null;enabled=false;configured=false;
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
      if(!row){status.textContent="Enter account details here, then Save Provider Draft. After the provider is saved, click Save Credentials in this same popup.";return;}
      const data=await api("status",{name:row.name});if(g===generation)show(data);
    }catch(_){if(g===generation){enabled=false;status.textContent="Account setup unavailable. Verify application workers.";}}
    finally{if(g===generation)sync();}
  });
  dialog.addEventListener("cancel",e=>{if(busy)e.preventDefault();});
  dialog.addEventListener("close",()=>{generation++;form.reset();enabled=false;configured=false;panel.hidden=true;row=null;sync();});
  form.addEventListener("change",sync);
  async function mutate(method,data,after){
    if(busy||!enabled||!row||!csrf)return;
    const g=generation;busy=true;sync();feedback(method==="configure"?"Saving account configuration…":"Processing…","info",true);
    try{const response=await api(method,{name:row.name,...data},true);if(g===generation)after(response);}
    catch(error){if(g===generation){const code=Number.isInteger(error.httpStatus)?" (HTTP "+error.httpStatus+")":"";try{const current=await api("status",{name:row.name});if(g===generation)show(current);}catch(_){if(g===generation){configured=false;status.textContent="Saved status unavailable";summary.textContent="";}}if(g===generation)feedback("Request not confirmed"+code+". Check the saved status before retrying.","error",true);}}
    finally{busy=false;if(g===generation)form.reset();sync();}
  }
  form.addEventListener("submit",e=>{
    e.preventDefault();if(save.disabled||!form.reportValidity())return;
    mutate("configure",{account_sid:id("twilio-sid").value,auth_token:id("twilio-token").value,
      calling_number:id("twilio-number").value,confirmation:"AUTHORIZE_TWILIO_ACCOUNT_CONFIGURATION"},data=>{if(data.saved===true&&data.configured===true){show(data);feedback("Account configuration saved successfully. Credentials stored securely. Click Verify Account Access.","success",true);}else{feedback(data.reason||"Account configuration was not saved. Please check your details.","error",true);}});
  });
  verify.addEventListener("click",()=>{if(!verify.disabled&&window.confirm("Authorize a read-only Twilio account request? No call will be placed."))mutate("verify",{confirmation:"AUTHORIZED_PROVIDER_ACCOUNT_READ"},data=>{feedback(data.state+" · "+data.reason,data.state==="Account access verified"?"success":"error",true);});});
  clear.addEventListener("click",()=>{if(!clear.disabled&&window.confirm("Remove the stored Twilio credentials?"))mutate("clear",{confirmation:"REMOVE_TWILIO_ACCOUNT_CONFIGURATION"},data=>{show(data);feedback(data.configured===false?"Credentials removed.":"Credential removal not confirmed.",data.configured===false?"success":"error",true);});});
})();
