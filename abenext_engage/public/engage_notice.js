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
  const LOSES={contacts:"Its follow-ups, planned calls and call reviews are deleted too.",followups:"A planned call for it is cancelled.",chat:"All messages of this chat are deleted.",
    rules:"Follow-ups are not called without a callback rule.",knowledge:"The AI no longer knows this text. If calls use it, press Turn On Calling again in Voice Studio."};
  let deleting=false;
  async function remove(kind,name,modified,title){
    if(deleting||!await confirm("“"+title+"” will be deleted. "+(LOSES[kind]||""),"Delete this record?"))return false;
    deleting=true;let problem="Not confirmed. Reload the page and check.";
    try{
      const csrf=document.querySelector('meta[name="engage-csrf"]')?.content||"";
      const response=await fetch("/api/method/abenext_engage.record_delete.delete",{method:"POST",credentials:"same-origin",cache:"no-store",headers:{"Accept":"application/json","Content-Type":"application/json","X-Frappe-CSRF-Token":csrf},body:JSON.stringify({kind,name,expected_modified:modified||null,confirmation:"DELETE_RECORD"})});
      const done=(await response.json()).message;
      if(response.ok&&done?.deleted===true)return true;
      problem=done?.reason||problem;
    }catch(_){}finally{deleting=false;}
    report(problem,"warning","Not deleted");return false;
  }
  function deleteButton(kind,row,title,after,disabled=false){
    const b=document.createElement("button");b.type="button";b.className="studio-reset";b.textContent="Delete";b.disabled=disabled;
    b.addEventListener("click",async()=>{if(await remove(kind,row.name,row.modified,title||"This record"))await after();});return b;
  }
  window.EngageNotice=Object.freeze({report,confirm,deleteButton});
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