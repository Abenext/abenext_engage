(() => {
"use strict";
// Your Business: what the AI knows about the company. A draft from the website is only shown; the owner saves it.
const id=k=>document.getElementById("business-"+k),form=id("form");if(!form)return;
const csrf=document.querySelector('meta[name="engage-csrf"]')?.content,parts=["about","offers","people","contact","questions","limits"],status=id("status"),drafting=id("draft-status");
let busy=false,saved=null,dirty=false;
for(let h=0;h<=24;h++){const name=(h%12||12)+(h%24<12?" am":" pm");if(h<24)id("meeting-from").add(new Option(name,String(h)));if(h)id("meeting-to").add(new Option(h===24?"12 midnight":name,String(h)));}
async function api(method,data){const r=await fetch("/api/method/abenext_engage.business."+method,{method:data?"POST":"GET",credentials:"same-origin",cache:"no-store",headers:{"Accept":"application/json",...(data?{"Content-Type":"application/json","X-Frappe-CSRF-Token":csrf}:{})},...(data?{body:JSON.stringify(data)}:{})}),p=await r.json();if(!r.ok||p.exc||!p.message)throw Error("Unavailable");return p.message;}
function sync(){for(const el of form.elements)el.disabled=busy||!saved;}
const sites=()=>id("websites").value.split(/[\s,]+/).filter(Boolean);
function grow(){for(const k of parts){const el=id(k);el.style.height="auto";el.style.height=Math.min(420,Math.max(el.scrollHeight+4,90))+"px";}}
function fill(d){saved=d;dirty=false;for(const k of parts)id(k).value=d[k];id("websites").value=d.websites.join(", ");id("web").checked=d.web;id("learn").checked=d.learn;
 id("meetings-box").hidden=!d.meetings_ready;id("meetings").checked=d.meetings;id("meeting-email").value=d.meeting_email;id("meeting-minutes").value=String(d.meeting_minutes);[id("meeting-from").value,id("meeting-to").value]=d.meeting_hours.split("-");
 id("meeting-note").textContent=d.meeting_problem?"An email could not be sent on "+d.meeting_problem+". Check the outgoing Email Account of this site.":"Empty: requests are only shown in Follow-ups.";
 const name=id("company");name.replaceChildren(d.company?"Company name: "+d.company+". ":"Your company name is missing. ");const link=document.createElement("a");link.href="/engage_settings";link.className="manual-link";link.textContent=d.company?"Change in Settings":"Add it in Settings";name.append(link);

 const w=d.website;status.textContent=(d.filled?"Saved. Chats and calls use this from now on.":"Nothing is saved yet.")+"";web(w);grow();sync();}
let timer=0;
function web(w){clearTimeout(timer);const going=w.state==="waiting"||w.state==="reading";
 id("read").textContent=w.state==="reading"&&w.total?"Reading your website: "+w.done+" of about "+w.total+" pages.":going?"Reading starts in a moment. If this stays for some minutes, the background workers of the server are not running.":w.pages?"The AI knows "+w.pages+" pages, read on "+w.at+"."+(w.state==="failed"?" The last try did not work, so this earlier copy is used.":""):w.state==="failed"?"The website could not be read. Check the address, then press Read Again.":"The website has not been read yet.";
 if(going)timer=setTimeout(async()=>{try{web((await api("details")).website);}catch(_){}},4000);}
id("again").addEventListener("click",async()=>{if(busy||!saved)return;if(dirty){id("read").textContent="Press Save first.";return;}busy=true;sync();try{const d=await api("read_again",{});if(d.website)web(d.website);else id("read").textContent=d.reason;}catch(_){id("read").textContent="This did not work. Reload the page and try again.";}finally{busy=false;sync();}});
form.addEventListener("input",()=>{dirty=true;grow();});
id("draft").addEventListener("click",async()=>{
 if(busy||!saved)return;if(!sites().length){drafting.textContent="Write your website first.";id("websites").focus();return;}
 if(parts.slice(0,5).some(k=>id(k).value.trim())&&!await window.EngageNotice.confirm("The draft replaces what is written in the boxes. Nothing is saved until you press Save.","Replace the text?"))return;
 busy=true;sync();drafting.textContent="Reading your website. This can take up to a minute\u2026";
 try{const d=await api("draft",{websites:sites()});if(d.ready){for(const k in d.draft)id(k).value=d.draft[k];dirty=true;grow();drafting.textContent="The draft is ready, from "+d.pages+" pages. Check every box, above all the prices, then press Save.";status.textContent="Not saved yet.";}else drafting.textContent=d.reason;}
 catch(_){drafting.textContent="This did not work. Try again, or fill in the boxes yourself.";}finally{busy=false;sync();}});
form.addEventListener("submit",async e=>{e.preventDefault();if(busy||!saved)return;
 const values={websites:sites(),web:id("web").checked,learn:id("learn").checked,meetings:id("meetings").checked,meeting_email:id("meeting-email").value.trim(),meeting_minutes:Number(id("meeting-minutes").value),meeting_hours:id("meeting-from").value+"-"+id("meeting-to").value};for(const k of parts)values[k]=id(k).value;
 busy=true;sync();let note="Not saved. Reload the page and try again.";try{const d=await api("save",{values});if(d.saved){fill(d);drafting.textContent="";note="";}else note=d.reason||note;}catch(_){}finally{busy=false;sync();if(note)status.textContent=note;}});
addEventListener("beforeunload",e=>{if(dirty&&!busy)e.preventDefault();});
sync();api("details").then(fill).catch(()=>{status.textContent="This page could not be loaded. Reload it.";});
})();
