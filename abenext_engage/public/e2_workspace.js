(() => {
  "use strict";
  const root = document.getElementById("e2-workspace");
  if (!root) return;
  const id = key => document.getElementById(key);
  const kind = root.dataset.e2Kind, dialog = id("e2-dialog"), form = id("e2-form");
  const fields = Array.from(form.querySelectorAll("[data-e2-field]"));
  const columns = Array.from(root.querySelectorAll("[data-e2-column]"), el => el.dataset.e2Column);
  const csrf = document.querySelector('meta[name="engage-csrf"]').content;
  let rows = [], links = {}, loaded = false, busy = false, selected = null, truncated = false, defaultTimezone = "";
  async function api(method, payload) {
    const opts = {credentials:"same-origin",cache:"no-store",headers:{"Accept":"application/json"}};
    let path = "/api/method/abenext_engage.e2_api." + method;
    if (payload) {
      opts.method = "POST"; opts.headers["Content-Type"] = "application/json";
      opts.headers["X-Frappe-CSRF-Token"] = csrf; opts.body = JSON.stringify({kind,...payload});
    } else path += "?" + new URLSearchParams({kind});
    const response = await fetch(path, opts), result = await response.json();
    if (!response.ok || result.exc || result.exception || !("message" in result)) {
      let detail = "Request failed";
      try {
        const messages = JSON.parse(result._server_messages || "[]");
        if (messages.length) {
          const parsed = JSON.parse(messages[messages.length - 1]);
          detail = parsed.message || detail;
        }
      } catch (_) {}
      throw Error(detail);
    }
    return result.message;
  }
  // Show policy eligibility before saving or scheduling; no implicit approval.
  function mobilePolicy(field){
    if(!field)return;
    const listId=field.id+"-approved-list";
    let list=id(listId),note=id(field.id+"-policy");
    if(!list){
      list=document.createElement("datalist");list.id=listId;
      field.setAttribute("list",listId);
      note=document.createElement("p");note.id=field.id+"-policy";note.className="studio-help";note.setAttribute("aria-live","polite");
      field.after(list,note);
      field.addEventListener("input",()=>mobilePolicy(field));
    }
    const policy=links.outgoing_numbers;
    const numbers=(policy?.rows||[]).map(r=>r.name);
    if(JSON.stringify(Array.from(list.options,o=>o.value))!==JSON.stringify(numbers)){
      list.replaceChildren(...numbers.map(n=>new Option(n,n)));
    }
    if(!policy?.available){note.textContent="Saved call policy unavailable. Contact can be saved; live calling needs operator review.";return;}
    if(!field.value){note.textContent="Enter the contact's own international number. Existing approved numbers are suggested.";return;}
    if(numbers.includes(field.value)){
      note.textContent="Number matches saved outgoing policy. Verify it belongs to this contact; live authorization and callback consent still required.";
      return;
    }
    note.textContent="Number not approved for outgoing calls. You can save the contact, but live callbacks need owner approval of the calling policy.";
  }
  function label(key,value) {
    return links[key]?.rows?.find(row => row.name === value)?.label || value || "—";
  }
  const callbackFeedback=new Map();
  const canSchedule=kind==="followups";
  async function callbackApi(method,params,post=false){
    let url="/api/method/abenext_engage.execution_api."+method;
    const opts={credentials:"same-origin",cache:"no-store",headers:{"Accept":"application/json"}};
    if(post){opts.method="POST";opts.headers["Content-Type"]="application/json";opts.headers["X-Frappe-CSRF-Token"]=csrf;opts.body=JSON.stringify(params);}
    else url+="?"+new URLSearchParams(params);
    const response=await fetch(url,opts),data=await response.json();
    if(!response.ok||data.exc||data.exception||!data.message)throw Error("Callback request unavailable");
    return data.message;
  }
  function chooseRule(rules){
    if(rules.length===1)return Promise.resolve(rules[0].name);
    return new Promise(resolve=>{
      const picker=document.createElement("dialog");picker.className="engage-record-view";
      picker.setAttribute("aria-label","Choose callback rule");
      const title=document.createElement("h3");title.textContent="Choose callback rule";
      const select=document.createElement("select");select.setAttribute("aria-label","Callback rule");
      select.add(new Option("Select a rule",""));rules.forEach(r=>select.add(new Option(r.label,r.name)));
      const next=document.createElement("button");next.type="button";next.className="studio-reset";next.textContent="Continue";next.disabled=true;
      const cancel=document.createElement("button");cancel.type="button";cancel.className="studio-reset";cancel.textContent="Cancel";
      select.addEventListener("change",()=>{next.disabled=!select.value;});
      next.addEventListener("click",()=>picker.close("continue"));cancel.addEventListener("click",()=>picker.close("cancel"));
      picker.addEventListener("close",()=>{const value=picker.returnValue==="continue"?select.value:"";picker.remove();resolve(value);},{once:true});
      picker.append(title,select,next,cancel);document.body.append(picker);picker.showModal();
    });
  }
  async function scheduleCallback(row){
    if(!canSchedule||busy||!loaded||!csrf||row.status!=="Pending"||row.activity==="Meeting"||row.callback_state)return;
    const note=(text,kind)=>{callbackFeedback.set(row.name,{text,kind});render();};
    busy=true;note("Checking callback eligibility…","working");
    let submitted=false;
    try{
      const options=await callbackApi("direct_callback_options",{kind,name:row.name});
      if(!options.available){note(options.reason||"Callback unavailable.","warning");return;}
      if(!Array.isArray(options.rules)||!options.rules.length||!options.follow_up)throw Error("Invalid options");
      const rule=await chooseRule(options.rules);
      if(!rule){callbackFeedback.delete(row.name);return;}
      const links={follow_up:options.follow_up,rule};
      const plan=await callbackApi("callback_preview",links);
      if(plan.eligible!==true){note(plan.reason||"Callback eligibility not confirmed.","warning");return;}
      if(!plan.digest||!plan.rule_revision)throw Error("Invalid plan");
      const ruleName=options.rules.find(r=>r.name===rule)?.label||"Selected callback rule";
      const text="The AI agent will call "+plan.number+" at "+plan.scheduled_local.slice(0,16).replace("T"," ")+" about: "+plan.subject+
        ". If nobody answers it tries again, up to "+plan.max_attempts+" call(s) in total, each up to "+Math.ceil(plan.max_seconds/60)+
        " min. Confirm that this person agreed to be called, that the subject may be shared with the AI, and that you accept the call charges.";
      if(!await window.EngageNotice.confirm(text,"Approve this call?")){callbackFeedback.delete(row.name);return;}
      note("Saving callback authorization…","working");
      submitted=true;
      const saved=await callbackApi("authorize_callback",{...links,approval_digest:plan.digest,rule_revision:plan.rule_revision,
        contact_permission:true,charges_confirmed:true,confirmation:"AUTHORIZE_SCHEDULED_CALLBACK"},true);
      if(!saved?.name||saved.state!=="Scheduled")throw Error("Authorization unconfirmed");
      row.callback_state=saved.state;row.callback_reason=saved.reason;
      callbackFeedback.delete(row.name);
      try{await refresh();}catch(_){note("Callback scheduled. Refresh to verify current state.","success");}
    }catch(_){
      note(submitted?"Callback not confirmed. Reload the page and check this follow-up before retrying.":"Callback check unavailable. Refresh and try the eligibility check again.","warning");
    }finally{busy=false;render();}
  }
  async function cancelCall(row){
    if(busy||!loaded||!csrf||!await window.EngageNotice.confirm("This call will not be made. The follow-up stays in the list.","Cancel this call?"))return;
    busy=true;callbackFeedback.set(row.name,{text:"Cancelling…",kind:"working"});render();let problem="The call could not be cancelled. Reload the page and check.";
    try{await callbackApi("cancel_callback",{name:row.callback_job,expected_modified:row.callback_modified},true);problem="";callbackFeedback.delete(row.name);await refresh();}
    catch(_){}finally{busy=false;if(problem)callbackFeedback.set(row.name,{text:problem,kind:"warning"});render();}
  }
  // A missed follow-up: the present time first, then the usual approval. With standing approval it is called by itself.
  async function callNow(row){
    if(busy||!loaded||!csrf)return;
    if(row.call_auto&&!await window.EngageNotice.confirm((row.call_renew_label==="Call Now"?"The AI agent will call this person in the next few minutes.":"The AI agent will call this person when working hours start again.")+" You accept the call charges.",row.call_renew_label+"?"))return;
    busy=true;callbackFeedback.set(row.name,{text:"Setting the new time…",kind:"working"});render();
    let problem="The new time was not saved. Reload the page and try again.";
    try{
      const done=await callbackApi("renew_time",{follow_up:row.name,expected_modified:row.modified},true);
      if(done.renewed){problem="";callbackFeedback.delete(row.name);await refresh();}else problem=done.reason||problem;
    }catch(_){if(!problem)problem="The time was changed. Reload the page.";}
    finally{busy=false;if(problem)callbackFeedback.set(row.name,{text:problem,kind:"warning"});render();}
    const fresh=rows.find(r=>r.name===row.name);
    if(!problem&&fresh&&fresh.call_can_approve)await scheduleCallback(fresh);
  }
  function render() {
    const query = id("e2-search").value.trim().toLowerCase();
    const matches = rows.filter(row => fields.some(field => String(label(field.dataset.e2Field,row[field.dataset.e2Field])).toLowerCase().includes(query)));
    const tbody = id("e2-list"); tbody.replaceChildren();
    matches.forEach(row => {
      const tr = document.createElement("tr");
      columns.forEach(key => {
        const td=document.createElement("td");td.textContent=label(key,row[key]);
        if(key==="status"&&canSchedule){
          const note=callbackFeedback.get(row.name);
          if(note||row.callback_state||row.call_note){
            const detail=document.createElement("div");detail.className="engage-callback-reason";
            detail.dataset.kind=note?.kind||(!row.callback_state&&row.call_note_kind)||"info";detail.setAttribute("aria-live","polite");
            detail.textContent=note?.text||(row.callback_state?row.callback_reason||"Callback: "+row.callback_state:row.call_note);td.append(detail);
            if(row.call_can_approve&&!row.callback_state&&!note){
              const approve=document.createElement("button");approve.type="button";approve.className="engage-approve-call";approve.textContent="Approve Call";
              approve.disabled=!loaded||!csrf||busy;approve.addEventListener("click",()=>scheduleCallback(row));td.append(approve);
            }
            if(row.callback_job&&!note){
              const stop=document.createElement("button");stop.type="button";stop.className="engage-approve-call";stop.textContent="Cancel Call";
              stop.disabled=!loaded||!csrf||busy;stop.addEventListener("click",()=>cancelCall(row));td.append(stop);
            }
            if(row.call_can_renew&&!row.callback_state&&!note){
              const again=document.createElement("button");again.type="button";again.className="engage-approve-call";again.textContent=row.call_renew_label;
              again.disabled=!loaded||!csrf||busy;again.addEventListener("click",()=>callNow(row));td.append(again);
            }
            if(row.meeting_action&&!note){
              const answer=document.createElement("button");answer.type="button";answer.className="engage-approve-call";answer.textContent=row.meeting_action;
              answer.disabled=!loaded||!csrf||busy;answer.addEventListener("click",()=>window.EngageMeetings.open(row,label("contact",row.contact),async()=>{try{await refresh();}catch(_){loaded=false;render();}}));td.append(answer);
            }
            if(row.call_link&&!row.callback_state&&!note){
              const link=document.createElement("a");link.className="manual-link engage-call-link";link.href=row.call_link;link.textContent="Open Voice Studio";td.append(link);
            }
          }
        }
        tr.append(td);
      });
      const td=document.createElement("td"), button=document.createElement("button");
      button.type="button";button.textContent="Edit";button.className="studio-reset provider-dismiss";
      button.disabled=!loaded||!csrf||busy;button.addEventListener("click",()=>open(row));td.append(button);if(canSchedule&&row.status==="Pending"&&row.activity!=="Meeting"&&!row.callback_state){
        const schedule=document.createElement("button");schedule.type="button";schedule.className="studio-reset";
        schedule.textContent="Approve Call";schedule.disabled=!loaded||!csrf||busy;
        schedule.addEventListener("click",()=>scheduleCallback(row));td.append(schedule);
      }
      td.append(window.EngageNotice.deleteButton(kind,row,label(columns[0],row[columns[0]]),async()=>{try{await refresh();}catch(_){loaded=false;render();}},!loaded||!csrf||busy));
      tr.append(td);tbody.append(tr);
    });
    if(!matches.length){const tr=document.createElement("tr"),td=document.createElement("td");td.colSpan=columns.length+1;td.textContent=loaded?"No matching records.":"Records unavailable.";tr.append(td);tbody.append(tr);}
    id("e2-list-status").textContent = loaded ? matches.length+" of "+rows.length+" records"+(truncated?" (latest 100 only)":"") : "Workflow unavailable. Verify schema, session and application workers.";
    id("e2-new").disabled = !loaded || !csrf || busy;
  }
  function fillTimezones(field,value=""){
    if(!field)return;
    field.replaceChildren(new Option("Select timezone",""));
    (links.timezones?.rows||[]).forEach(z=>field.add(new Option(z.label,z.name)));
    if(value&&!Array.from(field.options).some(o=>o.value===value))field.add(new Option(value,value));
    field.value=value;
  }
  const connectSelect=id("e2-connect-customer");
  function applyConnect(){
    if(!connectSelect)return;
    const item=(links.connect_customers?.rows||[]).find(r=>r.name===connectSelect.value),linked=connectSelect.value.startsWith("CONNECT-");
    const mobile=id("e2-mobile_number"),reference=id("e2-reference");
    mobile.readOnly=reference.readOnly=linked;
    if(linked){reference.value=connectSelect.value;mobile.value=item?.number||"";if(item)id("e2-contact_name").value=item.label.slice(0,100);}
    else if(reference.value.startsWith("CONNECT-")){reference.value="";mobile.value="";}
  }
  connectSelect?.addEventListener("change",applyConnect);
  function open(row=null) {
    if(!loaded||!csrf||busy)return;
    selected=row;form.reset();
    fields.forEach(field=>{
      const key=field.dataset.e2Field, val=row?.[key];
      if(field.hasAttribute("data-e2-link")){
        field.replaceChildren(new Option("Select record",""));
        (links[key]?.rows||[]).forEach(r=>field.add(new Option(r.label,r.name)));
        if(key==="contact"&&id("e2-contact-dialog"))field.add(new Option("+ Create New Contact","__new_contact__"));
        if(val&&!Array.from(field.options).some(o=>o.value===val))field.add(new Option("Existing linked record",val));
        field.disabled=false;
      }
      if(key==="timezone")fillTimezones(field,row?(val||""):defaultTimezone);
      else if(key==="due_time"){
        // Minute precision for new schedules avoids Safari's extra seconds segment.
        // Preserve existing schedules that actually have nonzero seconds.
        const time=String(val||"");
        field.step=/^\d{2}:\d{2}:[0-5][1-9]$|^\d{2}:\d{2}:[1-5]0$/.test(time)?"1":"60";
        field.value=row?time:"";
      }
      else if(row)field.value=val??"";
    });
    if(connectSelect){const items=links.connect_customers?.rows||[],ref=row?.reference||"";connectSelect.replaceChildren(new Option("Standalone contact",""),...items.map(r=>new Option(r.label,r.name)));if(ref.startsWith("CONNECT-")&&!items.some(r=>r.name===ref))connectSelect.add(new Option("Existing linked customer",ref));connectSelect.value=ref.startsWith("CONNECT-")?ref:"";connectSelect.disabled=Boolean(row);id("e2-connect-wrap").hidden=!items.length&&!connectSelect.value;applyConnect();}
    mobilePolicy(id("e2-mobile_number"));
    if(kind==="followups"&&id("e2-contact"))id("e2-contact").disabled=Boolean(row?.commitment);
    contactPrevious=id("e2-contact")?.value||"";
    const what={contacts:"contact",reviews:"call review",followups:"follow-up",commitments:"commitment"}[kind]||"record";
    id("e2-form-title").textContent=(row?"Edit ":"Add ")+what;id("e2-save").textContent="Save "+what;
    id("e2-message").textContent=Object.values(links).some(x=>x.truncated)?"Link lists show the latest 100 records.":"";
    id("e2-save").disabled=false;
    dialog.showModal();
  }
  let contactPrevious="";
  const contactSelect=id("e2-contact"), contactDialog=id("e2-contact-dialog"), contactForm=id("e2-contact-form");
  if(contactSelect&&contactDialog&&contactForm){
    let contactBusy=false;
    const save=id("e2-contact-save"),cancel=id("e2-contact-cancel"),close=id("e2-contact-close"),message=id("e2-contact-message");
    const dismiss=()=>{if(!contactBusy)contactDialog.close();};
    cancel.addEventListener("click",dismiss);
    close.addEventListener("click",dismiss);
    contactDialog.addEventListener("cancel",e=>{if(contactBusy)e.preventDefault();});
    contactDialog.addEventListener("close",()=>{if(dialog.open)contactSelect.focus();});
    contactSelect.addEventListener("change",()=>{
      if(contactSelect.value!=="__new_contact__"){if(contactSelect.value!==contactPrevious&&id("e2-call_review"))id("e2-call_review").value="";contactPrevious=contactSelect.value;return;}
      contactSelect.value=contactPrevious;
      if(busy||!loaded||!csrf||!dialog.open)return;
      contactForm.reset();
      mobilePolicy(id("e2-contact-new-mobile"));
      fillTimezones(id("e2-contact-new-timezone"),id("e2-timezone")?.value||defaultTimezone||"");
      message.textContent="";
      save.disabled=false;
      contactDialog.showModal();
      id("e2-contact-new-name").focus();
    });
    contactForm.addEventListener("submit",async e=>{
      e.preventDefault();
      if(contactBusy||busy||!loaded||!csrf||!dialog.open||!contactForm.reportValidity())return;
      contactBusy=true;busy=true;
      save.disabled=true;cancel.disabled=true;close.disabled=true;
      id("e2-save").disabled=true;save.setAttribute("aria-busy","true");
      message.textContent="Saving Contact…";
      try{
        const values=Object.fromEntries(new FormData(contactForm));
        const saved=await api("save_record",{kind:"contacts",values});
        if(saved?.duplicate){message.textContent=saved.duplicate;save.disabled=false;cancel.disabled=false;close.disabled=false;return;}
        if(!saved?.name||!saved.contact_name)throw Error("Contact save unconfirmed");
        const list=links.contact||(links.contact={rows:[],truncated:false});
        if(!list.rows.some(r=>r.name===saved.name))list.rows.unshift({name:saved.name,label:saved.contact_name,timezone:saved.timezone});
        if(!Array.from(contactSelect.options).some(o=>o.value===saved.name)){
          const create=Array.from(contactSelect.options).find(o=>o.value==="__new_contact__");
          contactSelect.add(new Option(saved.contact_name,saved.name),create||null);
        }
        contactSelect.value=saved.name;contactPrevious=saved.name;
        // Existing linked commitments/reviews belong to the previous contact.
        for(const key of ["commitment","call_review"]){const f=id("e2-"+key);if(f)f.value="";}
        id("e2-message").textContent="Contact saved and selected. Continue this record.";
        contactDialog.close();
      }catch(_){
        // Do not immediately retry an uncertain write.
        message.textContent="Contact save not confirmed. Cancel and check Contacts before creating another record.";
      }finally{
        contactBusy=false;busy=false;
        cancel.disabled=false;close.disabled=false;save.removeAttribute("aria-busy");
        id("e2-save").disabled=!loaded;
      }
    });
  }
  async function refresh(){
    const [records,options]=await Promise.all([api("list_records"),api("link_options")]);
    if(!Array.isArray(records?.rows)||!options||typeof options!=="object"||!Array.isArray(options.timezones?.rows)||!options.timezones.rows.length)throw Error("Invalid result");
    rows=records.rows;links=options;truncated=Boolean(records.truncated);loaded=true;render();
  }
  if(kind==="reviews"&&id("review-ai-generate")){
    const generate=id("review-ai-generate"),reviewStatus=id("review-ai-status");
    let reviewReady=false,reviewBusy=false;
    const updateReview=()=>{generate.disabled=!reviewReady||reviewBusy||busy||!csrf||!id("e2-call_log").value||!id("e2-agent").value;};
    async function reviewRequest(method,body){
      const opts={credentials:"same-origin",cache:"no-store",headers:{"Accept":"application/json"}};
      if(body){opts.method="POST";opts.headers["Content-Type"]="application/json";opts.headers["X-Frappe-CSRF-Token"]=csrf;opts.body=JSON.stringify(body);}
      const response=await fetch("/api/method/abenext_engage.ai_review_api."+method,opts),data=await response.json();
      if(!response.ok||data.exc||data.exception||!("message" in data))throw Error("Unavailable");
      return data.message;
    }
    reviewRequest("capability").then(data=>{reviewReady=data.enabled===true;reviewStatus.textContent=data.reason;}).catch(()=>{reviewStatus.textContent="AI review unavailable.";}).finally(updateReview);
    form.addEventListener("change",updateReview);
    new MutationObserver(updateReview).observe(dialog,{attributes:true,attributeFilter:["open"]});
    generate.addEventListener("click",async()=>{
      if(generate.disabled||!await window.EngageNotice.confirm("Authorize sending the selected call transcript to the AI provider? Charges and provider retention may apply. Existing notes are replaced only if a valid draft returns."))return;
      const call=id("e2-call_log").value,agent=id("e2-agent").value,notes=id("e2-summary").value;
      reviewBusy=true;busy=true;generate.setAttribute("aria-busy","true");id("e2-save").disabled=true;updateReview();
      reviewStatus.textContent="Generating one authorized review draft…";
      try{
        const data=await reviewRequest("generate",{call_log:call,agent,confirmation:"AUTHORIZE_ISOLATED_AI_REVIEW"});
        if(!data.verified){reviewStatus.textContent=data.reason||"Review not confirmed.";return;}
        if(dialog.open&&call===id("e2-call_log").value&&agent===id("e2-agent").value&&notes===id("e2-summary").value){
          id("e2-summary").value=data.summary;id("e2-status").value="Draft";
          reviewStatus.textContent="Draft generated. Check accuracy and choose the outcome manually before saving.";
        }else reviewStatus.textContent="Form changed during generation. Draft not applied.";
      }catch(_){reviewStatus.textContent="Result not confirmed. Check provider charges before another request.";}
      finally{generate.removeAttribute("aria-busy");reviewBusy=false;busy=false;id("e2-save").disabled=!loaded;updateReview();}
    });
  }
  id("e2-new").addEventListener("click",()=>open());
  id("e2-search").addEventListener("input",render);
  dialog.addEventListener("cancel",e=>{if(busy)e.preventDefault();});
  dialog.addEventListener("submit",e=>{if(busy&&e.target!==form)e.preventDefault();});
  form.addEventListener("submit",async e=>{
    e.preventDefault();
    if(busy||!loaded||!csrf||!form.reportValidity())return;
    const payload={values:Object.fromEntries(fields.map(f=>[f.dataset.e2Field,f.value]))};
    if(kind==="contacts"&&String(payload.values.reference||"").startsWith("CONNECT-"))payload.values.mobile_number="";
    if(selected){payload.name=selected.name;payload.expected_modified=selected.modified;}
    busy=true;id("e2-save").setAttribute("aria-busy","true");id("e2-save").disabled=true;id("e2-message").textContent="Saving…";
    try{
      const saved=await api("save_record",payload);
      if(saved?.duplicate){id("e2-message").textContent=saved.duplicate;return;}
      if(!saved?.name)throw Error("Save unconfirmed");
      try{await refresh();dialog.close();}
      catch(_){loaded=false;id("e2-message").textContent="Saved. Reload to refresh records.";}
    }catch(error){loaded=false;id("e2-message").textContent=error?.message||"Save not confirmed. Reload and check before retrying."; }
    finally{id("e2-save").removeAttribute("aria-busy");busy=false;id("e2-save").disabled=!loaded;render();}
  });
  fetch("/api/method/abenext_engage.e6_api.get_settings",{credentials:"same-origin",cache:"no-store",headers:{"Accept":"application/json"}})
    .then(async response=>{if(response.ok){const data=await response.json();defaultTimezone=data.message?.default_timezone||"";}})
    .catch(()=>{}).then(refresh).catch(()=>{loaded=false;render();});
})();
