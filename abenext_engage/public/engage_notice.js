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
  window.EngageNotice=Object.freeze({report,confirm});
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