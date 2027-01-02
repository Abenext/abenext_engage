(() => {
  "use strict";
  const root=document.getElementById("e4-workspace");
  if(!root)return;
  const id=key=>document.getElementById(key),status=id("e4-status");
  const csrf=document.querySelector('meta[name="engage-csrf"]').content;
  let rows=[],selected=null,loaded=false,busy=false,truncated=false;
  async function api(method,payload){
    const opts={credentials:"same-origin",cache:"no-store",headers:{"Accept":"application/json"}};
    if(payload){opts.method="POST";opts.headers["Content-Type"]="application/json";opts.headers["X-Frappe-CSRF-Token"]=csrf;opts.body=JSON.stringify(payload);}
    const response=await fetch("/api/method/abenext_engage.e4_api."+method,opts),result=await response.json();
    if(!response.ok||result.exc||result.exception||!("message" in result)){let detail="Request failed";try{const messages=JSON.parse(result._server_messages||"[]");if(messages.length){const parsed=JSON.parse(messages[messages.length-1]);detail=parsed.message||detail;}}catch(_){}throw Error(detail);}
    return result.message;
  }
  function appendRow(values,action,handler,disabled=false){
    const tr=document.createElement("tr");
    values.forEach(v=>{const td=document.createElement("td");td.textContent=v||"—";tr.append(td);});
    const td=document.createElement("td"),button=document.createElement("button");
    button.type="button";button.className="studio-reset provider-dismiss";button.textContent=action;button.disabled=disabled;
    button.addEventListener("click",handler);td.append(button);tr.append(td);id("e4-rows").append(tr);return td;
  }
  function empty(count,message){
    const tr=document.createElement("tr"),td=document.createElement("td");td.colSpan=count;td.textContent=message;tr.append(td);id("e4-rows").append(tr);
  }
  async function refresh(method){
    const result=await api(method);
    if(!Array.isArray(result?.rows))throw Error("Invalid list");
    rows=result.rows;truncated=Boolean(result.truncated);loaded=true;
  }
  function sourceLabel(item){
    return item.source_title?"Source: "+item.source_title+" · Revision: "+(item.source_modified||"Unknown"):"No source matched.";
  }
  if(root.dataset.e4Page==="knowledge"){
    const dialog=id("e4-dialog"),form=id("e4-form");
    const fields={title:id("e4-title"),source_type:id("e4-type"),language:id("e4-language"),question:id("e4-question"),content:id("e4-content"),status:id("e4-source-status")};
    function sync(){
      const faq=fields.source_type.value==="FAQ";
      id("e4-import-wrap").hidden=faq||Boolean(selected);id("e4-import").disabled=faq||Boolean(selected)||busy;
      id("e4-question-wrap").hidden=!faq;fields.question.disabled=!faq;fields.question.required=faq;
      fields.content.maxLength=faq?2000:12000;
      id("e4-content-label").textContent=faq?"FAQ answer *":"Reviewed reference text *";
      id("e4-save").disabled=busy||!loaded||!csrf;
    }
    function render(){
      const query=id("e4-search").value.trim().toLowerCase(),type=id("e4-type-filter").value;
      const matches=rows.filter(r=>(!type||r.source_type===type)&&[r.title,r.question,r.language,r.status,r.source_type].some(v=>String(v||"").toLowerCase().includes(query)));
      id("e4-rows").replaceChildren();
      matches.forEach(r=>appendRow([r.title,r.source_type,r.language,r.status],"Edit",()=>open(r),!loaded||!csrf||busy).append(window.EngageNotice.deleteButton("knowledge",r,r.title,async()=>{try{await refresh("list_knowledge");}catch(_){loaded=false;}render();},!loaded||!csrf||busy)));
      if(!matches.length)empty(5,loaded?"No matching knowledge sources.":"Knowledge unavailable.");
      status.textContent=loaded?matches.length+" of "+rows.length+" sources"+(truncated?" (latest 100 only)":""):"Knowledge unavailable. Verify the schema and application workers.";
      id("e4-new").disabled=!loaded||!csrf||busy;
    }
    function open(record=null){
      if(!loaded||!csrf||busy)return;
      selected=record;form.reset();id("e4-import-status").textContent="";
      if(record)Object.keys(fields).forEach(k=>{fields[k].value=record[k]??"";});
      id("e4-form-title").textContent=record?"Edit knowledge":"New knowledge";id("e4-message").textContent="";sync();dialog.showModal();
    }
    fields.source_type.addEventListener("change",sync);
    id("e4-import").addEventListener("change",async()=>{
      const file=id("e4-import").files[0],message=id("e4-import-status");
      if(!file||selected||busy||fields.source_type.value==="FAQ")return;
      if(!/\.(txt|pdf|docx|xlsx)$/i.test(file.name)||file.size>2097152){message.textContent="Select TXT, PDF, DOCX or XLSX up to 2 MiB.";return;}
      const kind=fields.source_type.value;
      busy=true;sync();message.textContent="Extracting document text…";
      try{
        const bytes=new Uint8Array(await file.arrayBuffer());
        let binary="";for(let i=0;i<bytes.length;i+=8192)binary+=String.fromCharCode(...bytes.subarray(i,i+8192));
        const response=await fetch("/api/method/abenext_engage.document_import.preview_extract",{method:"POST",credentials:"same-origin",cache:"no-store",redirect:"error",headers:{"Content-Type":"application/json","X-Frappe-CSRF-Token":csrf},body:JSON.stringify({filename:file.name,encoded:btoa(binary),confirmation:"EXTRACT_KNOWLEDGE_DRAFT"}),signal:AbortSignal.timeout(20000)});
        const result=(await response.json()).message;
        if(!response.ok||result?.extracted!==true)throw Error(result?.reason||"Extraction not confirmed.");
        if(!dialog.open||selected||fields.source_type.value!==kind)return;
        fields.content.value=result.content;fields.status.value="Draft";message.textContent="Text extracted. Review and save the draft; nothing sent to AI.";
      }catch(error){message.textContent="Document extraction not confirmed. Check file size, text and runtime.";}
      finally{busy=false;sync();id("e4-import").value="";}
    });
    id("e4-new").addEventListener("click",()=>open());
    id("e4-search").addEventListener("input",render);id("e4-type-filter").addEventListener("change",render);
    dialog.addEventListener("cancel",e=>{if(busy)e.preventDefault();});
    dialog.addEventListener("submit",e=>{if(busy&&e.target!==form)e.preventDefault();});
    form.addEventListener("submit",async e=>{
      e.preventDefault();if(busy||!loaded||!csrf||!form.reportValidity()||fields.content.value.length>fields.content.maxLength)return;
      const payload={values:Object.fromEntries(Object.entries(fields).map(([k,v])=>[k,v.value]))};
      if(selected){payload.name=selected.name;payload.expected_modified=selected.modified;}
      busy=true;id("e4-save").setAttribute("aria-busy","true");sync();id("e4-message").textContent="Saving…";
      try{
        const saved=await api("save_knowledge",payload);if(!saved?.name)throw Error("Save unconfirmed");
        try{await refresh("list_knowledge");dialog.close();}catch(_){loaded=false;id("e4-message").textContent="Saved. Reload to refresh.";}
      }catch(error){loaded=false;id("e4-message").textContent=error?.message||"Save not confirmed. Reload and check before retrying.";}
      finally{id("e4-save").removeAttribute("aria-busy");busy=false;sync();render();}
    });
    refresh("list_knowledge").then(render).catch(()=>{loaded=false;render();});return;
  }
  const dialog=id("e4-dialog");
  function renderHistory(){
    const query=id("e4-search").value.trim().toLowerCase();
    // One line for each website visitor, with the whole chat inside.
    const web=r=>/^WEB-[0-9a-f]{32}( |$)/.test(r.session_label),turns=r=>web(r)?rows.filter(x=>x.session_label===r.session_label).sort((a,b)=>String(a.creation).localeCompare(String(b.creation))):[r];
    const title=r=>web(r)?(r.session_label.slice(37)||"Website visitor "+r.session_label.slice(4,8).toUpperCase()):r.session_label;
    const first=rows.filter((r,i)=>!web(r)||rows.findIndex(x=>x.session_label===r.session_label)===i);
    const matches=first.filter(r=>turns(r).some(x=>[title(x),x.question,x.answer,x.source_title,x.match_status].some(v=>String(v||"").toLowerCase().includes(query))));
    id("e4-rows").replaceChildren();
    matches.forEach(r=>appendRow([title(r),r.question,r.match_status,r.source_title,r.creation],"View",()=>{
      id("e4-history-meta").textContent=title(r)+" · "+r.language+" · "+(r.mode==="AI test"?"AI":r.mode)+" · "+r.match_status+" · "+r.creation;
      id("e4-question-view").textContent=r.question;id("e4-answer-view").textContent=r.answer;id("e4-source-view").textContent=web(r)?"":sourceLabel(r);
      dialog.querySelectorAll(".e4-more-turns").forEach(n=>n.remove());
      const all=turns(r);if(web(r)){id("e4-question-view").textContent=all[0].question;id("e4-answer-view").textContent=all[0].answer;let last=id("e4-answer-view");
        for(const x of all.slice(1))for(const [kind,text] of [["user",x.question],["",x.answer]]){const n=document.createElement("div");n.className="e4-chat-bubble e4-more-turns "+kind;n.dir="auto";n.textContent=text;last.after(n);last=n;}}
      dialog.showModal();
    }).append(window.EngageNotice.deleteButton("chat",r,title(r),async()=>{try{await refresh("list_conversations");}catch(_){loaded=false;}renderHistory();},!csrf)));
    if(!matches.length)empty(6,loaded?"No chats yet.":"Chats unavailable.");
    status.textContent=loaded?matches.length+" of "+first.length+" chats"+(truncated?" (latest 100 only)":""):"Chats unavailable. Reload the page.";
  }
  id("e4-search").addEventListener("input",renderHistory);
  refresh("list_conversations").then(renderHistory).catch(()=>{loaded=false;renderHistory();});
  const chat=id("e4-chat-dialog"),form=id("e4-chat-form"),ask=id("e4-ask"),add=id("e4-chat-new"),note=id("e4-chat-status");
  let language="";
  fetch("/api/method/abenext_engage.e6_api.get_settings",{credentials:"same-origin",cache:"no-store",headers:{"Accept":"application/json"}}).then(async response=>{if(response.ok)language=(await response.json()).message?.default_language||"";}).catch(()=>{}).finally(()=>{add.disabled=!csrf;});
  add.addEventListener("click",()=>{
    form.reset();if(Array.from(id("e4-chat-language").options).some(o=>o.value===language))id("e4-chat-language").value=language;
    id("e4-chat-result").hidden=true;note.textContent="";ask.disabled=!csrf;chat.showModal();
  });
  for(const key of ["e4-chat-close","e4-chat-cancel"])id(key).addEventListener("click",()=>{if(!busy)chat.close();});
  chat.addEventListener("cancel",e=>{if(busy)e.preventDefault();});
  form.addEventListener("submit",async e=>{
    e.preventDefault();if(busy||!csrf||!form.reportValidity())return;
    busy=true;ask.disabled=true;ask.setAttribute("aria-busy","true");note.textContent="Looking up…";
    const payload={session_label:id("e4-session").value,language:id("e4-chat-language").value,question:id("e4-chat-question").value};
    try{
      const result=await api("ask",payload);
      if(!result?.name||typeof result.answer!=="string")throw Error("Unconfirmed");
      id("e4-chat-asked").textContent=payload.question;id("e4-chat-answer").textContent=result.answer;id("e4-chat-source").textContent=sourceLabel(result);
      id("e4-chat-result").hidden=false;id("e4-chat-question").value="";note.textContent="Saved. Ask another question or close.";ask.disabled=false;
      try{await refresh("list_conversations");}catch(_){loaded=false;}renderHistory();
    }catch(_){note.textContent="Answer not confirmed. Close this and check the list before asking again.";}
    finally{ask.removeAttribute("aria-busy");busy=false;}
  });
})();
