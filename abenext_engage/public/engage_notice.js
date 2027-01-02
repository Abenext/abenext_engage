(() => {
  "use strict";
  const queue=[];let dialog,heading,message,previous,invalidForm=null,active=null,cancel,accept;
  function next(){
    if(!queue.length)return;
    if(!dialog){
      dialog=document.createElement("dialog");dialog.className="engage-notice";
      dialog.setAttribute("aria-labelledby","engage-notice-title");dialog.setAttribute("aria-describedby","engage-notice-message");
      heading=document.createElement("h2");heading.id="engage-notice-title";
      message=document.createElement("p");message.id="engage-notice-message";
      const actions=document.createElement("div");actions.style.cssText="display:flex;justify-content:flex-end;gap:10px";
      cancel=document.createElement("button");cancel.type="button";cancel.textContent="Cancel";cancel.style.cssText="margin:0;background:white;color:#334155;border:1px solid #cbd5e1";
      accept=document.createElement("button");accept.type="button";accept.style.margin="0";
      cancel.addEventListener("click",()=>dialog.close("cancel"));
      accept.addEventListener("click",()=>dialog.close("accept"));
      actions.append(cancel,accept);dialog.append(heading,message,actions);document.body.append(dialog);
      dialog.addEventListener("cancel",e=>{e.preventDefault();dialog.close("cancel");});
      dialog.addEventListener("close",()=>{const item=active;active=null;if(previous?.isConnected)previous.focus();item?.resolve?.(dialog.returnValue==="accept");next();});
    }
    if(dialog.open||active)return;
    previous=document.activeElement;active=queue.shift();
    heading.textContent=active.title;message.textContent=active.text;dialog.dataset.kind=active.kind;
    cancel.hidden=!active.resolve;cancel.style.display=active.resolve?"block":"none";accept.textContent=active.resolve?"Confirm":"OK";
    dialog.returnValue="";dialog.showModal();(active.resolve?cancel:accept).focus();
  }
  function report(text,kind="error",title=null){if(text){queue.push({text:String(text),kind,title:title||({success:"Success",warning:"Please review",error:"Error"}[kind]||"Please review")});next();}return text;}
  function confirm(text,title="Confirm action"){return new Promise(resolve=>{queue.push({text:String(text),kind:"warning",title,resolve});next();});}
  // Every list deletes the same way: ask, delete on the server, then load the list again.
  const LOSES={contacts:"Follow-ups, planned calls and call reviews are deleted too.",followups:"Planned calls are cancelled.",chat:"All messages of this chat are deleted.",
    rules:"Follow-ups are not called without a callback rule.",knowledge:"The AI no longer knows this text. If calls use it, press Turn On Calling again in Voice Studio."};
  const UNSURE="Not confirmed. Reload the page and check.";
  let deleting=false;
  // Returns an empty text when the record is gone, otherwise the reason.
  async function removeOne(kind,name,modified){
    try{
      const csrf=document.querySelector('meta[name="engage-csrf"]')?.content||"";
      const response=await fetch("/api/method/abenext_engage.record_delete.delete",{method:"POST",credentials:"same-origin",cache:"no-store",headers:{"Accept":"application/json","Content-Type":"application/json","X-Frappe-CSRF-Token":csrf},body:JSON.stringify({kind,name,expected_modified:modified||null,confirmation:"DELETE_RECORD"})});
      const done=(await response.json()).message;
      return response.ok&&done?.deleted===true?"":done?.reason||UNSURE;
    }catch(_){return UNSURE;}
  }
  function deleteButton(kind,row,title,after,disabled=false){
    const b=document.createElement("button");b.type="button";b.className="studio-reset";b.textContent="Delete";b.disabled=disabled;
    removable(b,()=>removeOne(kind,row.name,row.modified),after,LOSES[kind]||"");
    b.addEventListener("click",async()=>{
      if(deleting||!await confirm("“"+(title||"This record")+"” will be deleted. "+(LOSES[kind]||""),"Delete this record?"))return;
      deleting=true;let problem;try{problem=await b.engageRemoval.run();}finally{deleting=false;}
      if(problem)report(problem,"warning","Not deleted");else await after();
    });return b;
  }
  // Lets a list delete several ticked rows with one question (engage_lists.js).
  function removable(button,run,after,loses=""){button.engageRemoval={run,after,loses};return button;}
  async function deleteMany(items,progress){
    if(deleting||!items.length||!await confirm(items.length+(items.length===1?" record":" records")+" will be deleted. "+items[0].removal.loses,"Delete all selected?"))return;
    deleting=true;const failed=[];
    try{
      for(const [i,item] of items.entries()){
        progress(i+1,items.length);let problem="";
        // A planned call may hold the records for a moment; wait for it.
        for(let attempt=0;attempt<4;attempt++){
          try{problem=await item.removal.run();}catch(_){problem=UNSURE;}
          if(!/right now/.test(problem))break;
          await new Promise(done=>setTimeout(done,2000));
        }
        if(problem)failed.push(item.title+": "+problem);
      }
    }finally{deleting=false;}
    try{await items[0].removal.after();}catch(_){}
    if(failed.length)report((items.length-failed.length)+" of "+items.length+" deleted. "+failed.slice(0,5).join(" ")+(failed.length>5?" And "+(failed.length-5)+" more.":""),"warning","Some records stay");
  }
  window.EngageNotice=Object.freeze({report,confirm,deleteButton,removable,deleteMany});
  document.addEventListener("invalid",e=>{
    const field=e.target;if(!field.form)return;if(invalidForm===field.form){e.preventDefault();return;}
    invalidForm=field.form;
    const label=Array.from(field.labels||[]).map(l=>l.textContent.trim().replace(/\s*\*$/,"")).filter(Boolean).join(" / ")||field.getAttribute("aria-label")||field.name||"Required field";
    const detail=field.validity?.valueMissing?"This field is required.":(field.validationMessage||"Enter a valid value.");
    // Do not open another modal during the browser's validation pass.
    // Show the actual field and reason once the invalid-event batch finishes.
    e.preventDefault();
    queueMicrotask(()=>{
      invalidForm=null;
      report(label+": "+detail,"warning");
    });
  },true);
})();