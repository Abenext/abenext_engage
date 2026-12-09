(() => {
  "use strict";
  const root = document.getElementById("e3-workspace");
  if (!root) return;
  const id = key => document.getElementById(key), rowsEl = id("e3-rows"), status = id("e3-status");
  const csrf = document.querySelector('meta[name="engage-csrf"]').content;
  let rules = [], rows = [], selected = null, busy = false, loaded = false, truncated = false, queueLabel = "";
  async function api(method, params={}, post=false) {
    let url = "/api/method/abenext_engage.e3_api." + method;
    const opts = {credentials:"same-origin",cache:"no-store",headers:{"Accept":"application/json"}};
    if (post) {opts.method="POST";opts.headers["Content-Type"]="application/json";opts.headers["X-Frappe-CSRF-Token"]=csrf;opts.body=JSON.stringify(params);}
    else if (Object.keys(params).length) url += "?" + new URLSearchParams(params);
    const response = await fetch(url,opts), result = await response.json();
    if (!response.ok || result.exc || result.exception || !("message" in result)) throw Error("Request failed");
    return result.message;
  }
  function row(values, action, handler, disabled=false) {
    const tr=document.createElement("tr");
    values.forEach(value=>{const td=document.createElement("td");td.textContent=value??"—";tr.append(td);});
    const td=document.createElement("td"),button=document.createElement("button");
    button.type="button";button.className="studio-reset provider-dismiss";button.textContent=action;button.disabled=disabled;
    button.addEventListener("click",handler);td.append(button);tr.append(td);rowsEl.append(tr);return td;
  }
  function empty(columns,message) {
    const tr=document.createElement("tr"),td=document.createElement("td");td.colSpan=columns;td.textContent=message;tr.append(td);rowsEl.append(tr);
  }
  async function loadRules() {
    const result=await api("list_rules");
    if(!Array.isArray(result?.rows))throw Error("Invalid response");
    rules=result.rows;truncated=Boolean(result.truncated);loaded=true;
  }
  if(root.dataset.e3Page==="rules"){
    const form=id("e3-form"),dialog=id("e3-dialog");
    const fields={rule_name:id("e3-name"),action_type:id("e3-action"),lead_minutes:id("e3-lead"),max_retries:id("e3-retries"),retry_minutes:id("e3-interval"),status:id("e3-rule-status")};
    function sync(){
      const reminder=fields.action_type.value==="Reminder";
      id("e3-lead-wrap").hidden=!reminder;id("e3-retry-wrap").hidden=reminder;
      fields.lead_minutes.disabled=!reminder;
      fields.max_retries.disabled=reminder;fields.retry_minutes.disabled=reminder;
      id("e3-save").disabled=busy||!loaded||!csrf;
    }
    function render(){
      const q=id("e3-search").value.trim().toLowerCase();
      const matches=rules.filter(r=>[r.rule_name,r.action_type,r.status].some(v=>String(v||"").toLowerCase().includes(q)));
      rowsEl.replaceChildren();
      matches.forEach(r=>row([r.rule_name,r.action_type,r.lead_minutes,r.max_retries,r.retry_minutes,r.status],"Edit",()=>open(r),!loaded||!csrf||busy));
      if(!matches.length)empty(7,loaded?"No matching rules.":"Rules unavailable.");
      status.textContent=loaded?matches.length+" of "+rules.length+" rules"+(truncated?" (latest 100 only)":""):"Automation unavailable. Verify schema and application workers.";
      id("e3-new").disabled=!loaded||!csrf||busy;
    }
    function open(record=null){
      if(busy||!loaded||!csrf)return;
      selected=record;form.reset();
      if(record)Object.keys(fields).forEach(k=>{fields[k].value=record[k]??"";});
      id("e3-form-title").textContent=record?"Edit rule":"New rule";id("e3-message").textContent="";sync();dialog.showModal();
    }
    fields.action_type.addEventListener("change",sync);
    id("e3-new").addEventListener("click",()=>open());
    id("e3-search").addEventListener("input",render);
    dialog.addEventListener("cancel",e=>{if(busy)e.preventDefault();});
    dialog.addEventListener("submit",e=>{if(busy&&e.target!==form)e.preventDefault();});
    form.addEventListener("submit",async e=>{
      e.preventDefault();if(busy||!loaded||!csrf||!form.reportValidity())return;
      const values=Object.fromEntries(Object.entries(fields).map(([k,v])=>[k,v.value]));
      if(values.action_type==="Reminder"){values.max_retries=0;values.retry_minutes=30;}
      const payload={values};if(selected){payload.name=selected.name;payload.expected_modified=selected.modified;}
      busy=true;id("e3-save").setAttribute("aria-busy","true");sync();id("e3-message").textContent="Saving…";
      try{
        const saved=await api("save_rule",payload,true);if(!saved?.name)throw Error("Unconfirmed");
        try{await loadRules();dialog.close();}catch(_){loaded=false;id("e3-message").textContent="Saved. Reload to refresh.";}
      }catch(_){loaded=false;id("e3-message").textContent="Save not confirmed. Reload before retrying.";}
      finally{id("e3-save").removeAttribute("aria-busy");busy=false;sync();render();}
    });
    loadRules().then(render).catch(()=>{loaded=false;render();});return;
  }
  const rule=id("e3-queue-rule"),filter=id("e3-state-filter"),dialog=id("e3-sim-dialog");
  let previewRequest=0, simulationRequest=0, queueReady=false,liveCallbacks=false,callbackBusy=false;
  const feedback=new Map();
  function renderQueue(){
    rowsEl.replaceChildren();
    const matches=rows.filter(r=>!filter.value||(r.callback_state||r.state)===filter.value);
    matches.forEach(r=>{
      const note=feedback.get(rule.value+":"+r.name);
      const actions=row([r.subject,r.contact_name,r.scheduled_local||"—",r.scheduled_utc,r.callback_state||r.state,note?.text||r.callback_reason||(r.state==="Blocked"?r.reason:!rule.value?r.reason:liveCallbacks?"Ready for eligibility check":"Preview only; live callback not enabled")],"Simulate",()=>openSim(r),!queueReady||!rule.value||r.state==="Blocked"||callbackBusy);
      const reason=actions.previousElementSibling;reason.classList.add("engage-callback-reason");reason.setAttribute("aria-live","polite");if(note)reason.dataset.kind=note.kind;
      if(liveCallbacks&&!r.callback_state&&r.state!=="Blocked"){
        const b=document.createElement("button");b.type="button";b.className="studio-reset";b.textContent="Authorize Callback";
        b.disabled=!queueReady||callbackBusy||!csrf;b.addEventListener("click",()=>authorize(r));actions.append(b);
      }
    });
    if(!matches.length)empty(7,queueReady?"No matching pending follow-ups.":"Loading follow-ups…");
    if(queueReady)status.textContent=matches.length+" of "+rows.length+" preview rows · "+queueLabel;
  }
  async function refreshQueue(){
    const request=++previewRequest, selectedRule=rule.value;
    queueReady=false;rows=[];renderQueue();
    id("e3-refresh").disabled=true;
    status.textContent="Loading follow-ups…";
    try{
      const result=await api("queue_preview",selectedRule?{rule:selectedRule}:{});
      if(request!==previewRequest)return;
      if(!Array.isArray(result?.rows))throw Error("Invalid response");
      rows=result.rows;liveCallbacks=result.live_callbacks_enabled===true;queueLabel="as of "+result.as_of_utc+(result.truncated?" · first 100 pending records":"");queueReady=true;renderQueue();
    }catch(_){if(request===previewRequest){status.textContent="Queue preview unavailable.";rowsEl.replaceChildren();empty(7,"Follow-ups unavailable. Refresh the list.");}}
    finally{if(request===previewRequest)id("e3-refresh").disabled=false;}
  }
  async function callbackApi(method,params,post=false){
    let url="/api/method/abenext_engage.execution_api."+method;
    const opts={credentials:"same-origin",cache:"no-store",headers:{"Accept":"application/json"}};
    if(post){opts.method="POST";opts.headers["Content-Type"]="application/json";opts.headers["X-Frappe-CSRF-Token"]=csrf;opts.body=JSON.stringify(params);}
    else url+="?"+new URLSearchParams(params);
    const response=await fetch(url,opts),result=await response.json();
    if(!response.ok||result.exc||result.exception||!result.message)throw Error("Callback unavailable");
    return result.message;
  }
  async function authorize(record){
    if(!queueReady||!liveCallbacks||callbackBusy||!csrf)return;
    const links={follow_up:record.name,rule:rule.value};
    const key=links.rule+":"+links.follow_up;
    const note=(text,kind)=>feedback.set(key,{text,kind});
    callbackBusy=true;note("Checking callback eligibility…","working");renderQueue();
    try{
      const plan=await callbackApi("callback_preview",links);
      if(rule.value!==links.rule){feedback.delete(key);return;}
      if(plan.eligible===false){note(plan.reason,"warning");return;}
      if(!plan.digest||!plan.rule_revision){note("Eligibility not confirmed. Refresh and check Voice Studio.","warning");return;}
      const text="Authorize a scheduled AI callback to "+plan.number+" at "+plan.scheduled_local+
        " for: "+plan.subject+". Up to "+plan.max_attempts+" paid attempt(s), each limited to "+plan.max_seconds+
        " seconds. Dispatch may occur within five minutes of the due time, only before approval expires at "+plan.until+
        ". By confirming, you verify that this recipient agreed to the callback, including permitted retries, and authorize provider charges and sharing the purpose with the AI after consent.";
      if(!await window.EngageNotice.confirm(text,"Authorize scheduled callback")){feedback.delete(key);return;}
      if(rule.value!==links.rule){feedback.delete(key);return;}
      note("Saving authorization…","working");renderQueue();
      const saved=await callbackApi("authorize_callback",{...links,approval_digest:plan.digest,rule_revision:plan.rule_revision,
          contact_permission:true,charges_confirmed:true,confirmation:"AUTHORIZE_SCHEDULED_CALLBACK"},true);
      if(!saved?.name||saved.state!=="Scheduled")throw Error("Unconfirmed");
      feedback.delete(key);
      await refreshQueue();
    }catch(_){
      note("Callback not confirmed. Refresh and check Execution Monitor before retrying.","warning");
    }finally{callbackBusy=false;renderQueue();}
  }
  function openSim(record){
    if(!queueReady||!rule.value)return;
    selected={follow_up:record.name,rule:rule.value};id("e3-sim-subject").textContent=record.subject;
    id("e3-used").value="0";id("e3-outcome").value="No answer";id("e3-sim-result").textContent="No real action will be sent.";dialog.showModal();
  }
  rule.addEventListener("change",refreshQueue);filter.addEventListener("change",renderQueue);id("e3-refresh").addEventListener("click",refreshQueue);
  dialog.addEventListener("close",()=>{simulationRequest++;id("e3-sim-run").disabled=false;id("e3-sim-run").removeAttribute("aria-busy");});
  id("e3-sim-run").addEventListener("click",async()=>{
    if(!selected||!id("e3-used").reportValidity()||id("e3-used").value==="")return;
    const request=++simulationRequest;id("e3-sim-run").disabled=true;id("e3-sim-run").setAttribute("aria-busy","true");id("e3-sim-result").textContent="Calculating…";
    try{
      const result=await api("retry_preview",{...selected,outcome:id("e3-outcome").value,retries_used:id("e3-used").value});
      if(request!==simulationRequest)return;
      id("e3-sim-result").textContent=result.state+" · "+result.reason+(result.scheduled_local?" · "+result.scheduled_local:"");
    }catch(_){if(request===simulationRequest)id("e3-sim-result").textContent="Simulation unavailable.";}
    finally{if(request===simulationRequest){id("e3-sim-run").disabled=false;id("e3-sim-run").removeAttribute("aria-busy");}}
  });
  loadRules().then(()=>{rule.replaceChildren(new Option("All follow-ups / choose rule",""));rules.forEach(r=>rule.add(new Option(r.rule_name+" — "+r.action_type,r.name)));rule.disabled=!rules.length;const eligible=rules.filter(r=>r.status==="Draft");if(eligible.length===1&&!truncated)rule.value=eligible[0].name;return refreshQueue();}).catch(()=>{status.textContent="Rule list unavailable.";refreshQueue();});
})();
