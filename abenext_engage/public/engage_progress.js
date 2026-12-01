(() => {
"use strict";
if(window.EngageProgress)return;
const original=window.fetch;
const pending=new Map();
let seq=0,bar,label,timer=0;
function ensure(){
 if(!document.body)return false;
 if(!bar){bar=document.createElement("div");bar.className="engage-progress";bar.setAttribute("role","progressbar");bar.setAttribute("aria-label","Request in progress");bar.hidden=true;
 label=document.createElement("div");label.className="engage-progress-label";label.setAttribute("role","status");label.setAttribute("aria-live","polite");label.hidden=true;
 document.body.append(bar,label);}
 return true;
}
function render(){
 if(!ensure())return;
 clearTimeout(timer);
 if(!pending.size){bar.hidden=true;label.hidden=true;return;}
 const values=[...pending.values()];
 label.textContent=values.length>1?"Processing "+values.length+" requests…":values[0];
 bar.hidden=false;label.hidden=false;
}
function begin(text="Processing…"){
 const key=++seq;pending.set(key,text);render();let finished=false;
 return ()=>{if(finished)return;finished=true;pending.delete(key);render();};
}
function describe(url,method){
 const action=url.pathname.split(".").pop().toLowerCase();
 if(/delete|remove|clear/.test(action))return "Deleting…";
 if(/save|configure|update|insert/.test(action))return "Saving…";
 if(/verify|test|preview|capability|^run$/.test(action))return method==="GET"?"Checking availability…":"Verifying / processing…";
 if(/upload|import|extract/.test(action))return "Processing upload…";
 return method==="GET"?"Loading…":"Processing…";
}
window.fetch=async function(input,init){
 let url,method;
 try{url=new URL(typeof input==="string"||input instanceof URL?input:input.url,location.href);method=(init?.method||input?.method||"GET").toUpperCase();}
 catch(_){return original.call(this,input,init);}
 if(url.origin!==location.origin||!url.pathname.startsWith("/api/"))return original.call(this,input,init);
 const finish=begin(describe(url,method));
 try{
  const response=await original.call(this,input,init);
  // Existing Engage clients consume JSON/text immediately; track body read as well.
  const fallback=setTimeout(finish,30000);
  for(const name of ["json","text","blob","arrayBuffer","formData"]){
   const read=response[name];if(typeof read!=="function")continue;
   try{Object.defineProperty(response,name,{configurable:true,value:async function(...args){try{return await read.apply(this,args);}finally{clearTimeout(fallback);finish();}}});}catch(_){}
  }
  // Responses with no body or unsuccessful HTTP status should never leave a spinner.
  if(!response.ok||response.status===204||response.body===null){clearTimeout(fallback);finish();}
  return response;
 }catch(error){finish();throw error;}
};
window.EngageProgress=Object.freeze({begin});
document.addEventListener("DOMContentLoaded",render,{once:true});
})();
