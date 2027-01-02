(() => {
"use strict";
// A saved credential appears as dots. The eye button loads it for as long as it is open;
// it is never put into the field value, so it cannot be submitted or autofilled.
const DOTS="••••••••••••••••",csrf=document.querySelector('meta[name="engage-csrf"]')?.content;
window.EngageStoredSecret={
 bind(field,{kind,name=()=>null,stored,empty}){
  let run=0;
  const paint=()=>{const saved=stored();field.placeholder=saved?DOTS:(typeof empty==="function"?empty():empty);field.classList.toggle("engage-stored",saved);};
  field.addEventListener("engage-credential-visibility",async e=>{
   const n=++run;paint();
   if(!e.detail?.visible||!stored()||field.value||!csrf)return;
   field.placeholder="Loading…";
   try{
    const r=await fetch("/api/method/abenext_engage.stored_secret.show",{method:"POST",credentials:"same-origin",cache:"no-store",redirect:"error",
     headers:{"Content-Type":"application/json",Accept:"application/json","X-Frappe-CSRF-Token":csrf},
     body:JSON.stringify({kind:typeof kind==="function"?kind():kind,name:name(),confirmation:"SHOW_STORED_CREDENTIAL"})});
    const value=(await r.json()).message?.value;
    if(n!==run||field.type!=="text"||field.value)return;
    if(!r.ok||!value)throw Error();
    field.placeholder=value;
   }catch(_){if(n===run)field.placeholder="Could not be shown. Try again.";}
  });
  paint();return paint;
 }
};
})();
