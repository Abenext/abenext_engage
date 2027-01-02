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
    const td=document.createElement("td");
    if(!action){tr.append(td);rowsEl.append(tr);return td;}
    const button=document.createElement("button");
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
      matches.forEach(r=>row([r.rule_name,r.action_type,r.lead_minutes,r.max_retries,r.retry_minutes,r.status==="Draft"?"Active":r.status],"Edit",()=>open(r),!loaded||!csrf||busy).append(window.EngageNotice.deleteButton("rules",r,r.rule_name,async()=>{try{await loadRules();}catch(_){loaded=false;}render();},!loaded||!csrf||busy)));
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
      if(values.action_type==="Reminder"){values.max_retries=0;values.retry_minutes=120;}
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
  const rule=id("e3-queue-rule"),filter=id("e3-state-filter");
  let previewRequest=0, queueReady=false,liveCallbacks=false,callbackBusy=false;
  const feedback=new Map();
  function renderQueue(){
    rowsEl.replaceChildren();
    const matches=rows.filter(r=>!filter.value||(r.callback_state||r.state)===filter.value);
    matches.forEach(r=>{
      const note=feedback.get(rule.value+":"+r.name);
      const actions=row([r.subject,r.contact_name,(r.scheduled_local||"—").slice(0,16).replace("T"," "),(r.scheduled_utc||"—").slice(0,16).replace("T"," "),r.callback_state||r.state,note?.text||r.callback_reason||(r.state==="Blocked"?r.reason:!rule.value?r.reason:liveCallbacks?(Date.parse(r.scheduled_utc)<Date.now()-300000?"Time has passed. Set a new date in Follow-ups.":"Ready to approve"):"Calling is not enabled on this site")]);
      const reason=actions.previousElementSibling;reason.classList.add("engage-callback-reason");reason.setAttribute("aria-live","polite");if(note)reason.dataset.kind=note.kind;
      if(liveCallbacks&&!r.callback_state&&r.state!=="Blocked"){
        const b=document.createElement("button");b.type="button";b.className="studio-reset";b.textContent="Approve Call";
        b.disabled=!queueReady||callbackBusy||!csrf;b.addEventListener("click",()=>authorize(r));actions.append(b);
      }
    });
    if(!matches.length)empty(7,queueReady?"No matching pending follow-ups.":"Loading follow-ups…");
    if(queueReady)status.textContent=matches.length+" of "+rows.length+" follow-ups"+(queueLabel?" · "+queueLabel:"");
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
      rows=result.rows;liveCallbacks=result.live_callbacks_enabled===true;queueLabel=result.truncated?"first 100 pending records":"";queueReady=true;renderQueue();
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
      const text="The AI agent will call "+plan.number+" at "+plan.scheduled_local.slice(0,16).replace("T"," ")+" about: "+plan.subject+
        ". If nobody answers it tries again, up to "+plan.max_attempts+" call(s) in total, each up to "+Math.ceil(plan.max_seconds/60)+
        " min. Confirm that this person agreed to be called, that the subject may be shared with the AI, and that you accept the call charges.";
      if(!await window.EngageNotice.confirm(text,"Approve this call?")){feedback.delete(key);return;}
      if(rule.value!==links.rule){feedback.delete(key);return;}
      note("Saving authorization…","working");renderQueue();
      const saved=await callbackApi("authorize_callback",{...links,approval_digest:plan.digest,rule_revision:plan.rule_revision,
          contact_permission:true,charges_confirmed:true,confirmation:"AUTHORIZE_SCHEDULED_CALLBACK"},true);
      if(!saved?.name||saved.state!=="Scheduled")throw Error("Unconfirmed");
      feedback.delete(key);
      await refreshQueue();
    }catch(_){
      note("Callback not confirmed. Check it in Follow-ups before retrying.","warning");
    }finally{callbackBusy=false;renderQueue();}
  }
  rule.addEventListener("change",refreshQueue);filter.addEventListener("change",renderQueue);id("e3-refresh").addEventListener("click",refreshQueue);
  loadRules().then(()=>{rule.replaceChildren(new Option("All follow-ups / choose rule",""));rules.forEach(r=>rule.add(new Option(r.rule_name+" — "+r.action_type,r.name)));rule.disabled=!rules.length;const eligible=rules.filter(r=>r.status==="Draft"&&r.action_type==="Callback");if(eligible.length)rule.value=eligible[0].name;return refreshQueue();}).catch(()=>{status.textContent="Rule list unavailable.";refreshQueue();});
})();
