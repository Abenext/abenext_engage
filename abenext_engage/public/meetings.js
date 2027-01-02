(() => {
"use strict";
// The owner's answer to a meeting request: confirm it, give another time, or say no. The client gets an email.
const csrf=()=>document.querySelector('meta[name="engage-csrf"]')?.content||"";
const el=(tag,cls="",text="")=>{const n=document.createElement(tag);if(cls)n.className=cls;if(text)n.textContent=text;return n;};
let number=0;
function field(title,input,help=""){const wrap=el("div","studio-field"),label=el("label","",title);input.id="meeting-field-"+(++number);label.htmlFor=input.id;wrap.append(label,input);if(help)wrap.append(el("p","studio-help",help));return wrap;}
function input(type,value,most){const n=el("input");n.type=type;n.value=value||"";if(most)n.maxLength=most;return n;}
async function api(method,data){const r=await fetch("/api/method/abenext_engage.meetings."+method,{method:"POST",credentials:"same-origin",cache:"no-store",headers:{"Accept":"application/json","Content-Type":"application/json","X-Frappe-CSRF-Token":csrf()},body:JSON.stringify(data)}),p=await r.json();if(!r.ok||p.exc||!p.message)throw Error("Unavailable");return p.message;}
function open(row,person,after){
 const box=el("dialog","provider-dialog engage-meeting"),head=el("div","provider-dialog-header"),title=el("h3","",person),shut=el("button","provider-close","\u00d7"),body=el("div","provider-dialog-body"),form=el("form");
 title.id="meeting-title";box.setAttribute("aria-labelledby",title.id);shut.type="button";shut.setAttribute("aria-label","Close");head.append(title,shut);
 const date=input("date",row.due_date),time=input("time",String(row.due_time||"").slice(0,5)),length=el("select"),mail=input("email",row.meeting_email,100),link=input("url",row.meeting_link,300),text=el("textarea");
 date.required=time.required=true;link.placeholder="https://meet.google.com/...";text.rows=2;text.maxLength=500;
 for(const m of [15,30,45,60,90])length.add(new Option(m+" minutes",String(m)));length.value=String(row.meeting_minutes||30);
 const when=el("div","business-meeting-row");when.append(field("Date *",date),field("Time *",time),field("Length",length));
 const state=el("p","studio-help"),buttons=el("div","studio-buttons"),yes=el("button","directory-open","Confirm Meeting"),no=el("button","studio-reset","Decline");state.setAttribute("role","status");yes.type="submit";no.type="button";buttons.append(yes,no);
 form.append(el("p","studio-help",[row.subject,row.meeting_how,"Times are "+String(row.timezone).split("/").pop().replace(/_/g," ")+" time"].filter(Boolean).join(" \u00b7 ")),when,
  field("Client's email",mail,"The client gets the answer here. Empty: no email is sent."),field("Meeting link",link,"For an online meeting: make it in Google Meet or Zoom and paste it here."),field("Message to the client",text),state,buttons);
 body.append(form);box.append(head,body);document.body.append(box);
 let busy=false;
 const lock=on=>{busy=on;for(const n of form.elements)n.disabled=on;};
 const close=()=>{if(!busy)box.close();};
 shut.addEventListener("click",close);box.addEventListener("cancel",e=>{if(busy)e.preventDefault();});box.addEventListener("close",()=>box.remove());
 async function send(method,data){
  lock(true);state.textContent="Saving\u2026";let done=null;
  try{done=await api(method,{name:row.name,expected_modified:row.modified,email:mail.value.trim(),message:text.value.trim(),...data});}catch(_){state.textContent="Not confirmed. Reload the page and check before you try again.";}
  lock(false);if(!done)return;
  if(done.saved){box.close();window.EngageNotice.report(done.reason,done.mailed?"success":"warning");await after();return;}
  if(done.taken&&!data.anyway){if(await window.EngageNotice.confirm(done.reason+" Use this time all the same?","Time is taken"))return send(method,{...data,anyway:true});state.textContent="Choose another time.";return;}
  state.textContent=done.reason;
 }
 form.addEventListener("submit",e=>{e.preventDefault();if(!busy)send("confirm",{date:date.value,time:time.value,minutes:Number(length.value),link:link.value.trim(),anyway:false});});
 no.addEventListener("click",async()=>{if(!busy&&await window.EngageNotice.confirm(mail.value.trim()?"The client gets an email that the meeting will not take place.":"No email is sent, because there is no address.","Decline this meeting?"))send("decline",{});});
 box.showModal();
}
window.EngageMeetings=Object.freeze({open});
})();
