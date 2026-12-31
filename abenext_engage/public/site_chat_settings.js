(() => {
"use strict";
const id=k=>document.getElementById(k),root=id("chat-channels"),form=id("site-chat");if(!root||!form)return;
const csrf=document.querySelector('meta[name="engage-csrf"]')?.content,status=id("site-chat-status");
let ready=false,busy=false,saved=null;
const field=k=>id("site-chat-"+k);
async function api(method,data){const r=await fetch("/api/method/abenext_engage.site_chat."+method,{method:data?"POST":"GET",credentials:"same-origin",cache:"no-store",headers:{"Accept":"application/json",...(data?{"Content-Type":"application/json","X-Frappe-CSRF-Token":csrf}:{})},...(data?{body:JSON.stringify(data)}:{})}),p=await r.json();if(!r.ok||p.exc||!p.message)throw Error("Unavailable");return p.message;}
function sync(){for(const el of form.elements)el.disabled=busy||!saved||!ready;field("code-box").hidden=!(saved?.on&&saved.code);field("need").hidden=ready;}
function fill(data){saved=data;field("on").checked=data.on;field("sites").value=data.sites.join("\n");for(const k of ["title","welcome","color","daily"])field(k).value=k==="color"?data[k].toLowerCase():data[k];field("lead").checked=data.lead;field("code").value=data.code;
 const box=field("sources");box.replaceChildren();for(const o of id("channel-source").options){if(!o.value)continue;const label=document.createElement("label"),tick=document.createElement("input"),text=document.createElement("span");label.className="studio-check-row";tick.type="checkbox";tick.value=o.value;tick.checked=data.sources.length?data.sources.includes(o.value):o.value===id("channel-source").value;text.textContent=o.textContent;label.append(tick,text);box.append(label);}
 status.textContent=data.on?"The chat is on. Today: "+data.today+" of "+data.daily+" messages.":"The chat is off.";sync();}
root.addEventListener("engage-channel",async e=>{const web=e.detail.type==="website";form.hidden=!web;if(!web)return;ready=e.detail.ready;if(e.detail.loading){saved=null;sync();return;}try{fill(await api("owner_settings"));}catch(_){saved=null;status.textContent="Settings could not be loaded. Reload the page.";sync();}});
form.addEventListener("submit",async e=>{e.preventDefault();if(busy||!saved||!ready||!form.reportValidity())return;
 const values={on:field("on").checked,sites:field("sites").value.split(/[\s,]+/).filter(Boolean),title:field("title").value,welcome:field("welcome").value,color:field("color").value,daily:Number(field("daily").value),lead:field("lead").checked,sources:Array.from(field("sources").querySelectorAll("input:checked"),x=>x.value)};
 busy=true;sync();let note="Not saved. Reload the page and try again.";try{const d=await api("save_settings",{values});if(d.saved){fill(d);note="";}else note=d.reason||note;}catch(_){}finally{busy=false;sync();if(note)status.textContent=note;}});
field("copy").addEventListener("click",async()=>{try{await navigator.clipboard.writeText(field("code").value);field("copy").textContent="Copied";}catch(_){field("code").select();}setTimeout(()=>{field("copy").textContent="Copy Code";},2000);});
field("try").addEventListener("click",()=>{id("channel-dialog").close();if(window.AbenextEngageChat)return;const s=document.createElement("script");s.src="/assets/abenext_engage/chat.js";s.dataset.key=saved.code.match(/data-key="([^"]+)"/)[1];document.body.append(s);});
})();
