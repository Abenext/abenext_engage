(() => {
"use strict";
const id=x=>document.getElementById(x),agent=id("studio-agent"),btn=id("phone-test-preflight"),status=id("phone-test-status"),results=id("phone-test-results");
if(!agent||!btn)return;
const field=k=>id("phone-test-"+k),flags=["greeting","recording","transcript","summary","artifact_consent"],csrf=document.querySelector('meta[name="engage-csrf"]')?.content;
let busy=false,generation=0;
function sync(){btn.disabled=busy||!csrf||!agent.value||!/^\+[1-9][0-9]{7,14}$/.test(field("number").value.trim())||!field("permission").checked||!field("charges").checked;}
function changed(){generation++;results.replaceChildren();status.textContent="Check the authorized test plan. No call will be sent.";if(!busy){delete btn.dataset.testState;btn.textContent="Check Telephone Test Readiness";}sync();}
for(const k of ["number","direction","seconds","permission","charges",...flags])field(k).addEventListener("input",changed);
agent.addEventListener("change",()=>{field("permission").checked=false;field("charges").checked=false;field("artifact_consent").checked=false;changed();});
btn.addEventListener("click",async()=>{
if(btn.disabled)return;
const g=generation,plan={number:field("number").value.trim(),direction:field("direction").value,seconds:Number(field("seconds").value)};
for(const k of flags)plan[k]=field(k).checked;
busy=true;sync();btn.dataset.testState="working";btn.textContent="Checking Test Readiness…";btn.setAttribute("aria-busy","true");status.textContent="Checking provider metadata and AI session. No call being placed.";
try{
const r=await fetch("/api/method/abenext_engage.telephone_test_api.preflight",{method:"POST",credentials:"same-origin",cache:"no-store",redirect:"error",signal:AbortSignal.timeout(55000),headers:{"Content-Type":"application/json","X-Frappe-CSRF-Token":csrf},body:JSON.stringify({agent:agent.value,plan,recipient_permission:true,charges_confirmed:true,confirmation:"CHECK_TELEPHONE_TEST_READINESS"})});
if(!r.ok)throw Error();const d=(await r.json()).message;if(g!==generation)return;
results.replaceChildren();for(const [key,value] of Object.entries(d?.checks||{})){const p=document.createElement("p");p.dataset.ready=String(value===true);p.textContent=(value===true?"Passed: ":"Not confirmed: ")+key.replaceAll("_"," ");results.append(p);}
status.textContent=d?.reason||"Readiness not confirmed. No call sent.";btn.dataset.testState=d?.verified===true?"success":"warning";btn.textContent=d?.verified===true?"Provider Readiness Passed · Retest":"Readiness Not Confirmed · Recheck";
}catch(_){if(g===generation){status.textContent="Readiness check not confirmed. No call sent.";btn.dataset.testState="error";btn.textContent="Check Failed · Recheck";}}
finally{busy=false;btn.setAttribute("aria-busy","false");if(g!==generation){delete btn.dataset.testState;btn.textContent="Check Telephone Test Readiness";}sync();}
});sync();
})();
