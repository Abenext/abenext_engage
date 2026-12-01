(() => {
  "use strict";
  const queue=[];let dialog,heading,message,previous,invalidForm=null;
  function next(){
    if(!queue.length)return;
    if(!dialog){
      dialog=document.createElement("dialog");dialog.className="engage-notice";
      dialog.setAttribute("aria-labelledby","engage-notice-title");dialog.setAttribute("aria-describedby","engage-notice-message");
      heading=document.createElement("h2");heading.id="engage-notice-title";heading.textContent="Please review";
      message=document.createElement("p");message.id="engage-notice-message";
      const close=document.createElement("button");close.type="button";close.textContent="OK";close.addEventListener("click",()=>dialog.close());
      dialog.append(heading,message,close);document.body.append(dialog);
      dialog.addEventListener("close",()=>{if(previous?.isConnected)previous.focus();next();});
    }
    if(dialog.open)return;previous=document.activeElement;const item=queue.shift();heading.textContent=item.title;message.textContent=item.text;dialog.dataset.kind=item.kind;dialog.showModal();
  }
  function report(text,kind="error",title=null){if(text){queue.push({text:String(text),kind,title:title||({success:"Success",warning:"Please review",error:"Error"}[kind]||"Please review")});next();}return text;}
  window.EngageNotice=Object.freeze({report});
  document.addEventListener("invalid",e=>{
    const field=e.target;if(!field.form||invalidForm===field.form)return;
    invalidForm=field.form;queueMicrotask(()=>{invalidForm=null;});
    report("Please complete or correct the required field before continuing.","warning");
  },true);
})();
