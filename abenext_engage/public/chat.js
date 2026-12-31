/* Abenext Engage website chat. One line on any page:
   <script async src="https://YOUR-ENGAGE-SITE/assets/abenext_engage/chat.js" data-key="..."></script> */
// Plain ASCII, so that it reads the same on a page with any character set.
(() => {
"use strict";
const me=document.currentScript;if(!me||window.AbenextEngageChat)return;window.AbenextEngageChat=true;
const key=me.dataset.key||"",base=new URL(me.src).origin+"/api/method/abenext_engage.site_chat.";
const hex=()=>Array.from(crypto.getRandomValues(new Uint8Array(16)),n=>n.toString(16).padStart(2,"0")).join("");
const slot="abenext-engage-chat:"+key;
let talk={visitor:hex(),lines:[]},look=null,busy=false;
try{const old=JSON.parse(sessionStorage.getItem(slot));if(/^[0-9a-f]{32}$/.test(old?.visitor)&&Array.isArray(old.lines))talk=old;}catch(_){}
const keep=()=>{try{sessionStorage.setItem(slot,JSON.stringify({visitor:talk.visitor,lines:talk.lines.slice(-60)}));}catch(_){}};
// Plain text body: the browser then sends it to another site without a separate permission request.
async function call(method,data){const r=await fetch(base+method+(data?"":"?key="+encodeURIComponent(key)),{method:data?"POST":"GET",credentials:"omit",cache:"no-store",referrerPolicy:"no-referrer",...(data?{headers:{"Content-Type":"text/plain;charset=UTF-8"},body:JSON.stringify({key,visitor:talk.visitor,...data})}:{})});
 if(!r.ok)throw Error("Unavailable");return (await r.json()).message;}
const words={en:{ai:"AI assistant",write:"Write a message",send:"Send",close:"Close chat",open:"Open chat",wait:"Writing\u2026",fail:"The message was not sent. Please try again.",lead:"Leave your name and number",name:"Your name",phone:"Mobile, e.g. +92 300 1234567",agree:"You may contact me about my question.",save:"Send my number",back:"Back to chat",thanks:"Thank you. Our team will contact you."},
 ur:{ai:"\u0627\u06d2 \u0622\u0626\u06cc \u0627\u0633\u0633\u0679\u0646\u0679",write:"\u0627\u067e\u0646\u0627 \u067e\u06cc\u063a\u0627\u0645 \u0644\u06a9\u06be\u06cc\u06ba",send:"\u0628\u06be\u06cc\u062c\u06cc\u06ba",close:"\u0686\u06cc\u0679 \u0628\u0646\u062f \u06a9\u0631\u06cc\u06ba",open:"\u0686\u06cc\u0679 \u06a9\u06be\u0648\u0644\u06cc\u06ba",wait:"\u062c\u0648\u0627\u0628 \u0644\u06a9\u06be\u0627 \u062c\u0627 \u0631\u06c1\u0627 \u06c1\u06d2\u2026",fail:"\u067e\u06cc\u063a\u0627\u0645 \u0646\u06c1\u06cc\u06ba \u06af\u06cc\u0627\u06d4 \u062f\u0648\u0628\u0627\u0631\u06c1 \u06a9\u0648\u0634\u0634 \u06a9\u0631\u06cc\u06ba\u06d4",lead:"\u0627\u067e\u0646\u0627 \u0646\u0627\u0645 \u0627\u0648\u0631 \u0646\u0645\u0628\u0631 \u0686\u06be\u0648\u0691\u06cc\u06ba",name:"\u0622\u067e \u06a9\u0627 \u0646\u0627\u0645",phone:"\u0645\u0648\u0628\u0627\u0626\u0644\u060c \u0645\u062b\u0644\u0627\u064b \u200e+92 300 1234567",agree:"\u0622\u067e \u0645\u06cc\u0631\u06d2 \u0633\u0648\u0627\u0644 \u06a9\u06d2 \u0628\u0627\u0631\u06d2 \u0645\u06cc\u06ba \u0645\u062c\u06be \u0633\u06d2 \u0631\u0627\u0628\u0637\u06c1 \u06a9\u0631 \u0633\u06a9\u062a\u06d2 \u06c1\u06cc\u06ba\u06d4",save:"\u0646\u0645\u0628\u0631 \u0628\u06be\u06cc\u062c\u06cc\u06ba",back:"\u0686\u06cc\u0679 \u067e\u0631 \u0648\u0627\u067e\u0633",thanks:"\u0634\u06a9\u0631\u06cc\u06c1\u06d4 \u06c1\u0645\u0627\u0631\u06cc \u0679\u06cc\u0645 \u0622\u067e \u0633\u06d2 \u0631\u0627\u0628\u0637\u06c1 \u06a9\u0631\u06d2 \u06af\u06cc\u06d4"}};
const css=`:host{all:initial!important}*{box-sizing:border-box;font-family:Inter,system-ui,-apple-system,"Segoe UI",Roboto,"Noto Sans Arabic",sans-serif}[hidden]{display:none!important}
button{font:inherit;cursor:pointer;border:0;background:none;color:inherit}
:focus-visible{outline:3px solid var(--c);outline-offset:2px}
.open{position:fixed;inset-block-end:20px;right:20px;z-index:2147483000;width:60px;height:60px;border-radius:50%;background:var(--c);color:var(--on);box-shadow:0 8px 24px rgba(0,11,32,.28);display:grid;place-items:center}
.open svg{width:28px;height:28px}
.box{position:fixed;bottom:20px;right:20px;z-index:2147483000;width:376px;max-width:calc(100vw - 32px);height:560px;max-height:calc(100dvh - 40px);display:flex;flex-direction:column;overflow:hidden;border-radius:16px;background:#fff;color:#000B20;box-shadow:0 16px 48px rgba(0,11,32,.3);font-size:15px;line-height:1.5}
.head{display:flex;align-items:center;gap:12px;padding:14px 16px;background:var(--c);color:var(--on)}
.head div{flex:1;min-width:0}.head strong{display:block;font-size:16px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.head small{font-size:13px}
.x{width:40px;height:40px;font-size:24px;line-height:1;border-radius:8px}.head :focus-visible{outline-color:currentColor}
.lines{flex:1;overflow-y:auto;padding:16px;display:flex;flex-direction:column;gap:10px;background:#F6F8FB}
.line{max-width:85%;padding:10px 14px;border-radius:14px;background:#fff;border:1px solid #E2E8F0;white-space:pre-wrap;overflow-wrap:anywhere;align-self:flex-start;margin:0}
.line.mine{align-self:flex-end;background:var(--c);color:var(--on);border-color:transparent}
.line.note{align-self:center;max-width:100%;background:none;border:0;color:#526178;font-size:13px;text-align:center;padding:2px}
form{display:flex;gap:8px;padding:12px;border-top:1px solid #E2E8F0;background:#fff}
textarea,input[type=text],input[type=tel]{flex:1;min-width:0;width:100%;padding:11px 12px;border:1px solid #94A3B8;border-radius:10px;background:#fff;color:#000B20;font-size:16px;line-height:22px;resize:none}
textarea{height:46px}::placeholder{color:#64748B}
.go{min-height:46px;padding:0 16px;border-radius:10px;background:var(--c);color:var(--on);font-weight:600}.go:disabled{opacity:.55;cursor:default}
.ask{padding:0 12px 12px;background:#fff;text-align:center}.ask button{min-height:32px;text-decoration:underline;color:#334155;font-size:14px}
.leave{flex:1;overflow-y:auto;flex-direction:column;border:0;padding:20px;gap:14px}.leave input[type=text],.leave input[type=tel]{flex:none}.leave strong{font-size:17px}
.leave label{display:flex;gap:10px;align-items:flex-start;font-size:14px}.leave input[type=checkbox]{width:20px;height:20px;margin:0;accent-color:var(--c);flex:none}
.bad{color:#B42318;font-size:14px;margin:0}
@media(max-width:480px){.box{inset:0;width:100%;max-width:none;height:100dvh;max-height:none;border-radius:0}}
@media(prefers-reduced-motion:no-preference){.open{transition:transform .15s}.open:hover{transform:scale(1.05)}}`;
function el(tag,cls,text){const n=document.createElement(tag);if(cls)n.className=cls;if(text)n.textContent=text;return n;}
function ink(color){const [r,g,b]=[1,3,5].map(i=>{const v=parseInt(color.slice(i,i+2),16)/255;return v<=.03928?v/12.92:((v+.055)/1.055)**2.4;});return 1.05/(.2126*r+.7152*g+.0722*b+.05)>=4.5?"#fff":"#000B20";}
function build(){
 const t=words[look.language==="Urdu"?"ur":"en"],host=el("div");host.lang=look.language==="Urdu"?"ur":"en";
 const root=host.attachShadow({mode:"open"}),style=el("style");style.textContent=css;
 host.style.setProperty("--c",look.color);host.style.setProperty("--on",ink(look.color));
 const open=el("button","open");open.type="button";open.setAttribute("aria-label",t.open);
 open.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" aria-hidden="true"><path d="M4 5h16v11H9l-5 4z"/></svg>';
 const box=el("div","box");box.hidden=true;box.setAttribute("role","dialog");box.setAttribute("aria-label",look.title);if(look.language==="Urdu")box.dir="rtl";
 const head=el("div","head"),name=el("div"),x=el("button","x","\u00d7");x.type="button";x.setAttribute("aria-label",t.close);name.append(el("strong","",look.title),el("small","",t.ai));head.append(name,x);
 const lines=el("div","lines");lines.setAttribute("role","log");lines.setAttribute("aria-live","polite");
 const form=el("form"),input=el("textarea"),go=el("button","go",t.send);input.maxLength=500;input.rows=1;input.dir="auto";input.placeholder=t.write;input.setAttribute("aria-label",t.write);go.type="submit";form.append(input,go);
 const ask=el("div","ask"),askButton=el("button","",t.lead);askButton.type="button";ask.append(askButton);ask.hidden=!look.lead;
 const leave=el("form","leave"),person=el("input"),phone=el("input"),tick=el("input"),label=el("label"),bad=el("p","bad"),save=el("button","go",t.save),back=el("button","",t.back);
 leave.hidden=true;leave.noValidate=true;person.type="text";person.maxLength=100;person.autocomplete="name";person.placeholder=t.name;person.setAttribute("aria-label",t.name);phone.type="tel";phone.maxLength=30;phone.autocomplete="tel";phone.dir="ltr";phone.placeholder=t.phone;phone.setAttribute("aria-label",t.phone);tick.type="checkbox";label.append(tick,el("span","",t.agree));bad.setAttribute("role","alert");save.type="submit";back.type="button";back.style.minHeight="40px";
 leave.append(el("strong","",t.lead),person,phone,label,bad,save,back);
 box.append(head,lines,form,ask,leave);root.append(style,open,box);document.body.append(host);
 function show(who,text){const p=el("p","line "+who,text);p.dir="auto";lines.append(p);lines.scrollTop=lines.scrollHeight;return p;}
 function add(who,text){talk.lines.push([who,text]);keep();show(who,text);}
 function page(form2){lines.hidden=form.hidden=form2;ask.hidden=form2||!look.lead;leave.hidden=!form2;(form2?person:input).focus();}
 if(look.welcome)show("",look.welcome);talk.lines.forEach(([who,text])=>show(who==="mine"||who==="note"?who:"",String(text)));
 open.addEventListener("click",()=>{box.hidden=false;open.hidden=true;lines.scrollTop=lines.scrollHeight;input.focus();});
 const shut=()=>{box.hidden=true;open.hidden=false;open.focus();};x.addEventListener("click",shut);box.addEventListener("keydown",e=>{if(e.key==="Escape")shut();});
 input.addEventListener("keydown",e=>{if(e.key==="Enter"&&!e.shiftKey&&!e.isComposing){e.preventDefault();form.requestSubmit();}});
 form.addEventListener("submit",async e=>{e.preventDefault();const text=input.value.trim();if(busy||!text)return;busy=go.disabled=true;input.value="";add("mine",text);const wait=show("note",t.wait),id=hex();
  let answer=null;
  // The same id is sent again when the server is busy, so a message is never answered twice.
  try{for(let n=0;n<4;n++){answer=await call("send",{id,text});if(!answer.busy)break;await new Promise(r=>setTimeout(r,2500));}}catch(_){answer=null;}
  wait.remove();if(answer?.answer)add("",answer.answer);else show("note",answer?.message||t.fail);busy=go.disabled=false;input.focus();});
 askButton.addEventListener("click",()=>page(true));back.addEventListener("click",()=>page(false));
 leave.addEventListener("submit",async e=>{e.preventDefault();if(save.disabled)return;bad.textContent="";save.disabled=true;try{const d=await call("leave",{name:person.value,phone:phone.value,agree:tick.checked});if(d.saved){leave.reset();page(false);add("note",t.thanks);}else bad.textContent=d.message||t.fail;}catch(_){bad.textContent=t.fail;}finally{save.disabled=false;}});
}
const start=()=>call("hello").then(d=>{look=d;build();}).catch(()=>{});
document.body?start():addEventListener("DOMContentLoaded",start);
})();
