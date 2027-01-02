/* Abenext Engage website chat. One line on any page:
   <script async src="https://YOUR-ENGAGE-SITE/assets/abenext_engage/chat.js" data-key="..."></script> */
// Plain ASCII, so that it reads the same on a page with any character set.
(() => {
"use strict";
const me=document.currentScript,show=!!me&&"ball" in me.dataset; // data-ball: only the ball, for the owner's settings page
if(!me||(window.AbenextEngageChat&&!show))return;if(!show)window.AbenextEngageChat=true;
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
.open{position:fixed;inset-block-end:20px;right:20px;z-index:2147483000;height:60px;min-width:60px;padding:0;border-radius:30px;border:2px solid #fff;background:var(--c);background:linear-gradient(140deg,color-mix(in srgb,var(--c) 78%,#fff),var(--c) 48%,color-mix(in srgb,var(--c) 80%,#000B20));color:var(--on);box-shadow:0 6px 20px rgba(0,11,32,.26),0 1px 4px rgba(0,11,32,.18);display:flex;align-items:center;justify-content:center}
.open>svg{width:28px;height:28px;flex:none;margin:0 14px;overflow:visible}
.tag{max-width:0;opacity:0;overflow:hidden;white-space:nowrap;font-size:15px;font-weight:600;line-height:1.6}
.open:focus-visible .tag{max-width:170px;opacity:1;padding-inline-start:20px}
.ring{position:absolute;inset:-2px;border-radius:inherit;border:2px solid var(--c);opacity:0;pointer-events:none}
@media(hover:hover){.open:hover .tag{max-width:170px;opacity:1;padding-inline-start:20px}.open:hover{box-shadow:0 12px 32px rgba(0,11,32,.34),0 2px 6px rgba(0,11,32,.2)}}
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
.ok{color:#067647}.bad{color:#B42318;font-size:14px;margin:0}
.dial{inset-block-end:92px}
.card{height:auto;width:340px}.pane{padding:20px;display:flex;flex-direction:column;gap:12px;text-align:center}
.pane p{margin:0}.ask2{font-size:17px;font-weight:600}.small{font-size:13px;color:#526178}.picks{display:flex;gap:10px;margin:4px 0}
.pick{flex:1;min-height:56px;padding:8px 10px;border-radius:12px;border:1px solid #94A3B8;background:#fff;color:#000B20;font-size:17px;font-weight:600}.pick:hover{border-color:var(--c)}.pick:disabled{opacity:.5}
.stop{background:#B42318;border-color:#B42318;color:#fff}.state{font-size:17px;min-height:26px}.time{font-size:22px;font-variant-numeric:tabular-nums;min-height:33px}
.said{font-size:15px;line-height:1.55;max-height:94px;overflow:hidden;display:flex;flex-direction:column;justify-content:flex-end}.said.you{color:#526178}
.links{display:flex;flex-direction:column;gap:6px}.links a{display:block;padding:9px 12px;border:1px solid #E2E8F0;border-radius:10px;background:#F6F8FB;color:#000B20;font-size:14px;text-decoration:underline;overflow-wrap:anywhere}
.mini{flex-direction:column;gap:8px;padding:12px;border:1px solid #E2E8F0;border-radius:12px;text-align:start}.mini input[type=text],.mini input[type=tel]{flex:none}
.pane{max-height:calc(100dvh - 90px);overflow-y:auto}.gate{flex-direction:column;gap:12px;padding:0;border:0;text-align:start}.gate label{display:flex;flex-direction:column;gap:5px;font-size:14px;font-weight:600}.gate input{flex:none;width:100%;padding:11px 12px;border:1px solid #94A3B8;border-radius:10px;background:#fff;color:#000B20;font-size:16px;line-height:22px}.gate input[aria-invalid]{border-color:#B42318}
.both{display:flex;justify-content:space-between;gap:12px}.both span{min-width:0}.mid{justify-content:center}.strong{font-size:16px;font-weight:700}.gate .bad{font-weight:400}
.must{color:#B42318}.step{flex:1;justify-content:flex-start}.swap{min-height:34px;padding:0 12px;border:1px solid currentColor;border-radius:17px;font-size:13px;font-weight:600}
.wide{width:100%}.plain{min-height:40px;text-decoration:underline;color:#334155}
.orb{display:block;width:168px;height:168px;margin:-10px auto -8px;pointer-events:none}
@media(max-width:480px){.box{inset:0;width:100%;max-width:none;height:100dvh;max-height:none;border-radius:0}.card{inset:auto 0 0 0;height:auto;border-radius:16px 16px 0 0}}
@media(prefers-reduced-motion:no-preference){.open{transition:transform .2s ease,box-shadow .2s ease;animation:arrive .45s cubic-bezier(.2,1.3,.4,1) backwards}.open:not(.dial){animation-delay:.1s}.tag{transition:max-width .3s ease,opacity .2s ease,padding .3s ease}
@keyframes arrive{from{transform:translateY(24px) scale(.6);opacity:0}}
.dial .ring{animation:ring 6s ease-out 2s infinite}@keyframes ring{0%{transform:scale(1);opacity:.55}22%,100%{transform:scale(1.35,1.5);opacity:0}}
.open:hover .ring{animation:none}.open:active{transform:scale(.96)}
@media(hover:hover){.open:hover{transform:translateY(-3px)}.dial:hover>svg .set{animation:shake .7s ease-in-out}.dial:hover>svg .wave{animation:wave 1s ease-in-out infinite}.dial:hover>svg .wave+.wave{animation-delay:.18s}.open:hover>svg .dot{animation:dot 1s ease-in-out infinite}.open:hover>svg .dot:nth-of-type(2){animation-delay:.15s}.open:hover>svg .dot:nth-of-type(3){animation-delay:.3s}}
.set{transform-box:fill-box;transform-origin:center}@keyframes shake{20%{transform:rotate(-14deg)}40%{transform:rotate(12deg)}60%{transform:rotate(-8deg)}80%{transform:rotate(5deg)}}
@keyframes wave{50%{opacity:.25}}@keyframes dot{30%{transform:translateY(-2.5px)}60%{transform:none}}}`;
function el(tag,cls,text){const n=document.createElement(tag);if(cls)n.className=cls;if(text)n.textContent=text;return n;}
function ink(color){const [r,g,b]=[1,3,5].map(i=>{const v=parseInt(color.slice(i,i+2),16)/255;return v<=.03928?v/12.92:((v+.055)/1.055)**2.4;});return 1.05/(.2126*r+.7152*g+.0722*b+.05)>=4.5?"#fff":"#000B20";}
const spoken={English:{connecting:"Connecting\u2026",listening:"Listening. Please speak.",speaking:"The AI is speaking\u2026",muted:"Your microphone is off.",end:"End call",mute:"Mute",unmute:"Unmute",again:"Call again",lead:"Leave your name and number",mic:"Your microphone could not be used. Allow the microphone for this website in your browser, then try again.",full:"All calls for now are used. Please try again later.",fail:"The call could not be connected. Please try again.",over:"Call ended. Thank you.",time:"The time for this call is over. You can call again.",quiet:"The call ended because nobody was speaking.",ask:"Please allow the microphone\u2026"},
 Urdu:{connecting:"\u06a9\u0627\u0644 \u0645\u0644 \u0631\u06c1\u06cc \u06c1\u06d2\u2026",listening:"\u0633\u0646 \u0631\u06c1\u0627 \u06c1\u06d2\u06d4 \u0628\u0627\u062a \u06a9\u06cc\u062c\u06cc\u06d2\u06d4",speaking:"\u0627\u06d2 \u0622\u0626\u06cc \u0628\u0648\u0644 \u0631\u06c1\u0627 \u06c1\u06d2\u2026",muted:"\u0622\u067e \u06a9\u0627 \u0645\u0627\u0626\u06cc\u06a9 \u0628\u0646\u062f \u06c1\u06d2\u06d4",end:"\u06a9\u0627\u0644 \u062e\u062a\u0645 \u06a9\u0631\u06cc\u06ba",mute:"\u0645\u0627\u0626\u06cc\u06a9 \u0628\u0646\u062f \u06a9\u0631\u06cc\u06ba",unmute:"\u0645\u0627\u0626\u06cc\u06a9 \u06a9\u06be\u0648\u0644\u06cc\u06ba",again:"\u062f\u0648\u0628\u0627\u0631\u06c1 \u06a9\u0627\u0644 \u06a9\u0631\u06cc\u06ba",lead:"\u0627\u067e\u0646\u0627 \u0646\u0627\u0645 \u0627\u0648\u0631 \u0646\u0645\u0628\u0631 \u0686\u06be\u0648\u0691\u06cc\u06ba",mic:"\u0645\u0627\u0626\u06cc\u06a9 \u0627\u0633\u062a\u0639\u0645\u0627\u0644 \u0646\u06c1\u06cc\u06ba \u06c1\u0648 \u0633\u06a9\u0627\u06d4 \u0628\u0631\u0627\u0624\u0632\u0631 \u0645\u06cc\u06ba \u0627\u0633 \u0648\u06cc\u0628 \u0633\u0627\u0626\u0679 \u06a9\u0648 \u0645\u0627\u0626\u06cc\u06a9 \u06a9\u06cc \u0627\u062c\u0627\u0632\u062a \u062f\u06cc\u06ba\u060c \u067e\u06be\u0631 \u062f\u0648\u0628\u0627\u0631\u06c1 \u06a9\u0648\u0634\u0634 \u06a9\u0631\u06cc\u06ba\u06d4",full:"\u0627\u0628\u06be\u06cc \u0645\u0632\u06cc\u062f \u06a9\u0627\u0644 \u0646\u06c1\u06cc\u06ba \u06c1\u0648 \u0633\u06a9\u062a\u06cc\u06d4 \u062a\u06be\u0648\u0691\u06cc \u062f\u06cc\u0631 \u0628\u0639\u062f \u06a9\u0648\u0634\u0634 \u06a9\u0631\u06cc\u06ba\u06d4",fail:"\u06a9\u0627\u0644 \u0646\u06c1\u06cc\u06ba \u0645\u0644 \u0633\u06a9\u06cc\u06d4 \u062f\u0648\u0628\u0627\u0631\u06c1 \u06a9\u0648\u0634\u0634 \u06a9\u0631\u06cc\u06ba\u06d4",over:"\u06a9\u0627\u0644 \u062e\u062a\u0645 \u06c1\u0648 \u06af\u0626\u06cc\u06d4 \u0634\u06a9\u0631\u06cc\u06c1\u06d4",time:"\u0627\u0633 \u06a9\u0627\u0644 \u06a9\u0627 \u0648\u0642\u062a \u067e\u0648\u0631\u0627 \u06c1\u0648 \u06af\u06cc\u0627\u06d4 \u0622\u067e \u062f\u0648\u0628\u0627\u0631\u06c1 \u06a9\u0627\u0644 \u06a9\u0631 \u0633\u06a9\u062a\u06d2 \u06c1\u06cc\u06ba\u06d4",quiet:"\u062e\u0627\u0645\u0648\u0634\u06cc \u06a9\u06cc \u0648\u062c\u06c1 \u0633\u06d2 \u06a9\u0627\u0644 \u062e\u062a\u0645 \u06c1\u0648 \u06af\u0626\u06cc\u06d4",ask:"\u0645\u0627\u0626\u06cc\u06a9 \u06a9\u06cc \u0627\u062c\u0627\u0632\u062a \u062f\u06cc\u06ba\u2026"}};

/* A voice call with the AI. The server gives a token for one call; the sound then goes straight to Google. */
/* The ball during a call. It moves with the sound: the visitor's voice and the AI's. The owner chooses the style and three colours. */
const tone=h=>[1,3,5].map(i=>parseInt(h.slice(i,i+2),16));
function blend(a,b){const m=a.map((v,i)=>(v+b[i])/2),top=Math.max(...m)||1,want=Math.max(...a,...b);return m.map(v=>Math.round(v*want/top));} // as bright as the brighter one
function glow(levels,design){
 const c=el("canvas","orb"),g=c.getContext("2d"),size=168,dpr=Math.min(2,window.devicePixelRatio||1),R=54,still=matchMedia("(prefers-reduced-motion:reduce)").matches,WHITE=[255,255,255];
 c.width=c.height=size*dpr;c.setAttribute("aria-hidden","true");c.start=c.redraw=()=>{};if(!g)return c;
 const rgba=(h,a)=>"rgba("+h.join(",")+","+a+")";
 let time=0,last=0,you=0,ai=0,on=0;
 function spot(x,y,radius,h,a){const f=g.createRadialGradient(x,y,0,x,y,radius);f.addColorStop(0,rgba(h,a));f.addColorStop(.45,rgba(h,a*.6));f.addColorStop(1,rgba(h,0));g.fillStyle=f;g.fillRect(x-radius,y-radius,2*radius,2*radius);}
 const fill=(r,f)=>{g.fillStyle=f;g.fillRect(-r,-r,2*r,2*r);};
 function waves(r,loud){
  g.lineCap="round";const e=r*.82;
  for(let w=2;w>=0;w--){const high=r*(.05+.52*loud)*(1-.25*w),fade=g.createLinearGradient(-e,0,e,0),a=(1-.3*w)*(.45+.55*on);fade.addColorStop(0,rgba(WHITE,0));fade.addColorStop(.25,rgba(WHITE,a));fade.addColorStop(.75,rgba(WHITE,a));fade.addColorStop(1,rgba(WHITE,0));
   g.beginPath();for(let x=-e;x<=e;x+=1.5){const n=x/e;g.lineTo(x,Math.sin(n*(3.4+w)+time*(2.1+w*.6)+w*1.5)*high*(1-n*n)**2);}
   g.strokeStyle=fade;g.globalAlpha=.25;g.lineWidth=6;g.stroke();g.globalAlpha=1;g.lineWidth=2.4-.5*w;g.stroke();}
 }
 // Four soft leaves that turn over each other.
 function petals(r,loud,sets){
  sets.forEach(([h1,h2],i)=>{const bend=.07+.17*loud;g.save();g.rotate(time*(.5+.1*i)*(i%2?-1:1)+i*1.57);g.beginPath();
   for(let k=0;k<=72;k++){const t=k/72*Math.PI*2,d=r*.9*(1+bend*Math.sin(2*t+time*1.3+i)+bend*.6*Math.sin(3*t-time*1.7+i*2));g.lineTo(Math.cos(t)*d+r*.1,Math.sin(t)*d);}
   const f=g.createLinearGradient(-r,0,r,0);f.addColorStop(0,rgba(h1,.95));f.addColorStop(.5,rgba(h1,.45));f.addColorStop(1,rgba(h2,.06));g.fillStyle=f;g.fill();g.restore();});
  spot(0,0,r*(.6+.3*loud),WHITE,.95);
 }
 function draw(){
  const look=design(),[A,B,C]=look.colors.map(tone),AB=blend(A,B),BC=blend(B,C),loud=Math.max(you,ai),r=R*(1+.1*loud),turn=time*.6;
  g.setTransform(dpr,0,0,dpr,size*dpr/2,size*dpr/2);g.clearRect(-size/2,-size/2,size,size);
  // the light around the ball, in the colour of the side that it shines from
  [[A,0],[B,2.1],[C,3.9]].forEach(([h,p])=>spot(Math.cos(turn+p)*r*.3,Math.sin(turn+p)*r*.3,r*1.2,h,(.2+.25*loud)*(.5+.5*on)));
  if(look.style==="petals"){petals(r,loud,[[A,AB],[C,BC],[B,A],[BC,C]]);return;}
  g.save();g.beginPath();g.arc(0,0,r,0,7);g.clip();fill(r,rgba(B,1));
  if(look.style==="wheel"&&g.createConicGradient){
   const f=g.createConicGradient(turn*1.3,0,0);[A,AB,B,BC,C,BC,B,AB,A].forEach((h,i)=>f.addColorStop(i/8,rgba(h,1)));fill(r,f);
   spot(Math.cos(-time)*r*.12*loud,Math.sin(-time)*r*.12*loud,r*(.62+.4*loud),WHITE,1);spot(0,0,r*.3,WHITE,1);g.restore();return;}
  // The first and the third colour stay on opposite sides: mixed, they would turn grey.
  [[BC,3.2,.55,1],[C,3.9,.75,.85],[AB,1,.5,.9],[A,0,.66,1.15],[A,-.9,.8,.7]].forEach(([h,p,d,w],i)=>{const q=turn+p+.35*Math.sin(time*.9+i*1.7),f=r*(d+.1*Math.sin(time*1.1+i*2));spot(Math.cos(q)*f,Math.sin(q)*f,r*w,h,1);});
  const shine=g.createRadialGradient(0,-r*.8,0,0,-r*.8,r*.75);shine.addColorStop(0,rgba(WHITE,.5));shine.addColorStop(1,rgba(WHITE,0));fill(r,shine);
  waves(r,loud);g.restore();
 }
 function frame(now){
  if(!c.isConnected)return;requestAnimationFrame(frame);const step=Math.min(.05,(now-last)/1000||0);last=now;if(!c.offsetWidth)return;
  const l=levels(),near=(a,b)=>a+(b-a)*(1-Math.exp(-step*(b>a?18:6)));you=near(you,l.you);ai=near(ai,l.ai);on=near(on,l.ready?1:0);time+=step*(.7+1.6*Math.max(you,ai));draw();}
 c.start=()=>{if(still){time=2;on=1;draw();}else requestAnimationFrame(frame);};
 c.redraw=()=>{if(still)draw();};
 return c;
}
if(show){window.EngageVoiceBall=glow;return;}
const LIVE="wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContentConstrained?access_token=";
const MIC='registerProcessor("engage-mic",class extends AudioWorkletProcessor{process(i){const c=i[0][0];if(c)this.port.postMessage(c.slice());return true;}});';
const b64=bytes=>{let s="";for(let i=0;i<bytes.length;i+=8192)s+=String.fromCharCode(...bytes.subarray(i,i+8192));return btoa(s);};
async function startCall(language,on){
 // The context starts inside the click, otherwise a phone keeps it silent.
 const Ctx=window.AudioContext||window.webkitAudioContext;if(!Ctx||!navigator.mediaDevices?.getUserMedia)throw Error("mic");
 const ctx=new Ctx();ctx.resume().catch(()=>{});
 let stream,ws,node,source,clock,open=0,attempt=0,done=false,muted=false,ready=false,playAt=0,playing=[],left=0,quiet=0,you="",ai="",kept=[];const id=hex();
 const flush=()=>{if((you.trim()||ai.trim())&&kept.length<60)kept.push([you.trim().slice(0,2000),ai.trim().slice(0,2000)]);you=ai="";};
 function report(){flush();if(!kept.length)return;const body=JSON.stringify({key,visitor:talk.visitor,id,lines:kept});kept=[];
  if(!navigator.sendBeacon?.(base+"heard",new Blob([body],{type:"text/plain;charset=UTF-8"})))fetch(base+"heard",{method:"POST",credentials:"omit",keepalive:true,headers:{"Content-Type":"text/plain;charset=UTF-8"},body}).catch(()=>{});}
 function silence(){playing.forEach(n=>{try{n.stop();}catch(_){}});playing=[];playAt=0;}
 function end(why){if(done)return;done=true;clearInterval(clock);clearTimeout(open);removeEventListener("pagehide",leavePage);silence();node?.disconnect();source?.disconnect();stream?.getTracks().forEach(t=>t.stop());if(ws&&ws.readyState<2)ws.close(1000,"done");ctx.close().catch(()=>{});report();on.end(why);}
 const leavePage=()=>end("closed");
 function play(data){const raw=atob(data),pcm=new Float32Array(raw.length>>1);for(let i=0;i<pcm.length;i++){let v=raw.charCodeAt(2*i)|raw.charCodeAt(2*i+1)<<8;if(v>32767)v-=65536;pcm[i]=v/32768;}
  if(!pcm.length)return;const buffer=ctx.createBuffer(1,pcm.length,24000),n=ctx.createBufferSource();buffer.copyToChannel(pcm,0);n.buffer=buffer;n.connect(ear);playAt=Math.max(playAt,ctx.currentTime+.06);n.start(playAt);playAt+=buffer.duration;playing.push(n);n.onended=()=>{playing=playing.filter(x=>x!==n);};}
 // The microphone's own rate becomes 16 kHz, 100 ms at a time.
 const ear=ctx.createAnalyser(),wave=new Uint8Array(512);ear.fftSize=512;ear.connect(ctx.destination);let heard=0,count=0,sum=0,seen=0;const out=new Int16Array(1600);let fill=0;const step=ctx.sampleRate/16000;
 function mic(samples){if(!ready||ws.readyState!==1)return;let power=0;for(const v of samples)power+=v*v;heard=Math.max(heard*.8,Math.sqrt(power/samples.length));for(const v of samples){sum+=v;seen++;if(++count>=step){count-=step;const s=Math.max(-1,Math.min(1,muted?0:sum/seen));sum=seen=0;out[fill++]=s*32767;if(fill===1600){fill=0;ws.send(JSON.stringify({realtimeInput:{audio:{mimeType:"audio/pcm;rate=16000",data:b64(new Uint8Array(out.buffer))}}}));}}}}
 const api={end:()=>end("you"),mute(){muted=!muted;return muted;},levels(){let power=0;if(playing.length){ear.getByteTimeDomainData(wave);for(const v of wave)power+=((v-128)/128)**2;}return {ready,you:muted?0:Math.min(1,Math.max(0,heard-.008)*7),ai:Math.min(1,Math.sqrt(power/512)*4.5)};}};
 on.control(api);
 try{
  try{stream=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true,autoGainControl:true,channelCount:1}});}catch(_){throw Error("mic");}
  if(done){stream.getTracks().forEach(t=>t.stop());return;}
  on.state("connecting");
  source=ctx.createMediaStreamSource(stream);
  try{const url=URL.createObjectURL(new Blob([MIC],{type:"text/javascript"}));await ctx.audioWorklet.addModule(url);URL.revokeObjectURL(url);node=new AudioWorkletNode(ctx,"engage-mic");node.port.onmessage=e=>mic(e.data);}
  catch(_){node=ctx.createScriptProcessor(4096,1,1);node.onaudioprocess=e=>mic(e.inputBuffer.getChannelData(0));} // a website that forbids worklets
  if(done){node.disconnect();return;}
  source.connect(node);node.connect(ctx.destination);
  await connect();
  addEventListener("pagehide",leavePage);
 }catch(x){end(["mic","full","who"].includes(x.message)?x.message:"fail");}
 // When the newest voice model is not open to this account, the next one is tried, without the visitor noticing.
 async function connect(){
  let d=null;for(;attempt<4;attempt++){d=await call("talk",{id,language,agree:true,attempt:String(attempt)});if(done)return;if(d.full)throw Error("full");if(d.who)throw Error("who");if(d.token||!d.again)break;}
  if(!d?.token)throw Error("fail");left=d.seconds;
  const mine=ws=new WebSocket(LIVE+encodeURIComponent(d.token));mine.binaryType="arraybuffer";
  const next=()=>{clearTimeout(open);if(done||ready||ws!==mine)return;attempt++;if(attempt<4)connect().catch(()=>end("fail"));else end("fail");};
  clearTimeout(open);open=setTimeout(()=>{const old=mine;next();old.close(1000,"slow");},8000);
  mine.onopen=()=>mine.send(JSON.stringify({setup:{}}));
  mine.onclose=()=>{if(ws!==mine)return;if(ready)end("over");else next();};
  mine.onmessage=e=>{if(ws!==mine)return;let m;try{m=JSON.parse(typeof e.data==="string"?e.data:new TextDecoder().decode(e.data));}catch(_){return;}
   if(m.setupComplete&&!ready){clearTimeout(open);ready=true;ws.send(JSON.stringify({realtimeInput:{text:d.first}}));on.state("live");
    clock=setInterval(()=>{left--;quiet=playing.length||muted?0:quiet+1;on.tick(left,playing.length>0,muted);if(left<=0)end("time");else if(quiet>=45)end("quiet");},1000);}
   if(m.toolCall)for(const f of m.toolCall.functionCalls||[])tool(mine,f);
   const c=m.serverContent;if(!c)return;
   if(c.inputTranscription?.text){if(ai.trim())flush();you+=c.inputTranscription.text;quiet=0;on.said(you,ai);}
   if(c.outputTranscription?.text){ai+=c.outputTranscription.text;on.said(you,ai);}
   if(c.groundingMetadata?.webSearchQueries?.length)on.pages(c.groundingMetadata.webSearchQueries.map(q=>({page:"Google: "+q,url:GOOGLE+encodeURIComponent(q)})));
   if(c.interrupted)silence();
   for(const p of c.modelTurn?.parts||[])if(/^audio\/pcm/.test(p.inlineData?.mimeType||""))play(p.inlineData.data);
  };
 }
 // What the AI asks for during the call: a fact from the company's website, or the contact form.
 async function tool(socket,f){
  let response={result:"Not available"};quiet=0;
  try{
   if(f.name==="company_information"){const d=await call("look",{id,query:String(f.args?.query||"").slice(0,400)});response=d.results?.length?{results:d.results}:{result:"Nothing was found on the website for these words."};if(d.results?.length)on.pages(d.results);}
   else if(f.name==="meeting_request"){const a=f.args||{},t=v=>String(v??"").slice(0,300);response=await call("meet",{id,topic:t(a.topic),date:t(a.date),time:t(a.time),timezone:t(a.timezone),how:t(a.how),confirmed:a.confirmed===true});}
   else if(f.name==="contact_form"){on.contact(String(f.args?.name||""),String(f.args?.phone||""));response={result:"The form is on the visitor's screen. The visitor checks the details and presses Send. Nothing was sent yet."};}
  }catch(_){}
  if(!done&&socket.readyState===1)socket.send(JSON.stringify({toolResponse:{functionResponses:[{id:f.id,name:f.name,response}]}}));
 }
}
const GOOGLE="https://www.google.com/search?q=";
function googled(q){const a=el("a","","Google: "+q);a.href=GOOGLE+encodeURIComponent(q);a.target="_blank";a.rel="noopener";a.dir="auto";return a;}
/* Before the first message or call: who is it? Where Urdu is offered, in both languages, because none is chosen yet. */
function gate(done){
 const f=el("form","gate"),fields={};f.noValidate=true;
 const two=(tag,cls,en,ur)=>{const n=el(tag,cls),a=el("span","",en),b=el("span","",ur);a.lang="en";a.dir="ltr";b.lang="ur";b.dir="rtl";n.append(a);if(look.urdu)n.append(b);return n;};
 f.append(two("p","both strong","Please introduce yourself","\u067e\u06c1\u0644\u06d2 \u0627\u067e\u0646\u0627 \u062a\u0639\u0627\u0631\u0641 \u06a9\u0631\u0627\u0626\u06cc\u06ba"));
 for(const [name,type,auto,en,ur,hint,enBad,urBad] of [["name","text","name","Full name","\u067e\u0648\u0631\u0627 \u0646\u0627\u0645","","Write your full name.","\u0627\u067e\u0646\u0627 \u067e\u0648\u0631\u0627 \u0646\u0627\u0645 \u0644\u06a9\u06be\u06cc\u06ba\u06d4"],["email","email","email","Email","\u0627\u06cc \u0645\u06cc\u0644","name@example.com","Write a correct email address.","\u062f\u0631\u0633\u062a \u0627\u06cc \u0645\u06cc\u0644 \u0644\u06a9\u06be\u06cc\u06ba\u06d4"],["phone","tel","tel","Mobile number","\u0645\u0648\u0628\u0627\u0626\u0644 \u0646\u0645\u0628\u0631","+92 300 1234567","Write the number with its country code.","\u0646\u0645\u0628\u0631 \u0645\u0644\u06a9 \u06a9\u06d2 \u06a9\u0648\u0688 \u06a9\u06d2 \u0633\u0627\u062a\u06be \u0644\u06a9\u06be\u06cc\u06ba\u06d4"]]){
  const label=el("label"),input=el("input"),bad=two("span","both bad",enBad,urBad);input.type=type;input.name=name;input.autocomplete=auto;input.maxLength=name==="name"?60:100;input.required=true;input.setAttribute("aria-required","true");input.placeholder=hint;input.dir=name==="name"?"auto":"ltr";input.setAttribute("aria-label",look.urdu?en+" / "+ur:en);bad.hidden=true;bad.setAttribute("role","alert");const title=two("span","both",en,ur),star=el("b","must"," *");star.setAttribute("aria-hidden","true");title.firstChild.append(star);label.append(title,input,bad);f.append(label);fields[name]=[input,bad];
  input.addEventListener("input",()=>{bad.hidden=true;input.removeAttribute("aria-invalid");});}
 const go=el("button","go wide"),wrong=el("p","bad");go.type="submit";go.append(two("span","both mid","Continue","\u0622\u06af\u06d2 \u0628\u0691\u06be\u06cc\u06ba"));wrong.setAttribute("role","alert");
 f.append(two("p","both small","We may use these details to contact you about your question.","\u06c1\u0645 \u0622\u067e \u06a9\u06d2 \u0633\u0648\u0627\u0644 \u06a9\u06d2 \u0628\u0627\u0631\u06d2 \u0645\u06cc\u06ba \u0627\u0646 \u062a\u0641\u0635\u06cc\u0644\u0627\u062a \u067e\u0631 \u0631\u0627\u0628\u0637\u06c1 \u06a9\u0631 \u0633\u06a9\u062a\u06d2 \u06c1\u06cc\u06ba\u06d4"),wrong,go);
 f.addEventListener("submit",async e=>{e.preventDefault();if(go.disabled)return;go.disabled=true;wrong.textContent="";
  try{const values={};for(const k in fields)values[k]=fields[k][0].value.trim();const d=await call("join",values);
   if(d.saved){talk.known=true;keep();done();return;}
   let first=null;for(const k in fields){if(!d.wrong?.[k])continue;fields[k][1].hidden=false;fields[k][0].setAttribute("aria-invalid","true");first=first||fields[k][0];}first?.focus();if(d.message)wrong.textContent=d.message;
  }catch(_){wrong.textContent="Not sent. Please try again."+(look.urdu?" \u062f\u0648\u0628\u0627\u0631\u06c1 \u06a9\u0648\u0634\u0634 \u06a9\u0631\u06cc\u06ba\u06d4":"");}finally{go.disabled=false;}});
 f.start=()=>fields.name[0].focus();return f;
}
function languages(pick){const row=el("div","picks"),out=[];for(const [value,text,lang] of [["Urdu","\u0627\u0631\u062f\u0648","ur"],["English","English","en"]]){const b=el("button","pick",text);b.type="button";b.lang=lang;b.addEventListener("click",()=>pick(value));row.append(b);out.push(b);}
 const h=el("p","ask2","\u0627\u067e\u0646\u06cc \u0632\u0628\u0627\u0646 \u0686\u0646\u06cc\u06ba");h.dir="rtl";h.lang="ur";return [h,el("p","ask2","Choose your language"),row,out[0]];}
let shown=null;
function build(opened){
 shown?.remove();const tongue=look.urdu?talk.lang||look.language:"English",urdu=tongue==="Urdu",t=words[urdu?"ur":"en"],host=shown=el("div");host.lang=urdu?"ur":"en";
 const root=host.attachShadow({mode:"open"});
 // A style sheet object also works on websites whose security policy forbids inline styles.
 try{const sheet=new CSSStyleSheet();sheet.replaceSync(css);root.adoptedStyleSheets=[sheet];}catch(_){root.append(el("style","",css));}
 host.style.setProperty("--c",look.color);host.style.setProperty("--on",ink(look.color));
 const open=el("button","open");open.type="button";open.setAttribute("aria-label",t.open);
 open.innerHTML='<svg viewBox="0 0 28 28" aria-hidden="true"><path fill="currentColor" d="M7 3h14a5 5 0 0 1 5 5v8a5 5 0 0 1-5 5h-7.2l-5 4.3A1.1 1.1 0 0 1 7 24.5V21a5 5 0 0 1-5-5V8a5 5 0 0 1 5-5z"/><g fill="var(--c)"><circle class="dot" cx="8.8" cy="12" r="1.7"/><circle class="dot" cx="14" cy="12" r="1.7"/><circle class="dot" cx="19.2" cy="12" r="1.7"/></g></svg>';
 const tag=(button,en,ur)=>{const n=el("span","tag",urdu?ur:en);n.setAttribute("aria-hidden","true");button.prepend(el("span","ring"),n);};tag(open,"Chat with us","\u0686\u06cc\u0679 \u06a9\u0631\u06cc\u06ba");
 const box=el("div","box");box.hidden=true;box.setAttribute("role","dialog");box.setAttribute("aria-label",look.title);if(urdu)box.dir="rtl";
 const head=el("div","head"),name=el("div"),x=el("button","x","\u00d7");x.type="button";x.setAttribute("aria-label",t.close);name.append(el("strong","",look.title),el("small","",t.ai));
 const swap=el("button","swap",urdu?"English":"\u0627\u0631\u062f\u0648");swap.type="button";swap.lang=urdu?"en":"ur";swap.addEventListener("click",()=>{if(busy)return;talk.lang=urdu?"English":"Urdu";keep();build(true);});head.append(name,swap,x);
 const lines=el("div","lines");lines.setAttribute("role","log");lines.setAttribute("aria-live","polite");
 const form=el("form"),input=el("textarea"),go=el("button","go",t.send);input.maxLength=500;input.rows=1;input.dir="auto";input.placeholder=t.write;input.setAttribute("aria-label",t.write);go.type="submit";form.append(input,go);
 const ask=el("div","ask"),askButton=el("button","",t.lead);askButton.type="button";ask.append(askButton);ask.hidden=!look.lead;
 const leave=el("form","leave"),person=el("input"),phone=el("input"),tick=el("input"),label=el("label"),bad=el("p","bad"),save=el("button","go",t.save),back=el("button","",t.back);
 leave.hidden=true;leave.noValidate=true;person.type="text";person.maxLength=100;person.autocomplete="name";person.placeholder=t.name;person.setAttribute("aria-label",t.name);phone.type="tel";phone.maxLength=30;phone.autocomplete="tel";phone.dir="ltr";phone.placeholder=t.phone;phone.setAttribute("aria-label",t.phone);tick.type="checkbox";label.append(tick,el("span","",t.agree));bad.setAttribute("role","alert");save.type="submit";back.type="button";back.style.minHeight="40px";
 leave.append(el("strong","",t.lead),person,phone,label,bad,save,back);
 const step=el("div","pane step");step.hidden=true;box.append(head,step,lines,form,ask,leave);root.append(open,box);document.body.append(host);
 function show(who,text){const p=el("p","line "+who,text);p.dir="auto";lines.append(p);lines.scrollTop=lines.scrollHeight;return p;}
 function add(who,text){talk.lines.push([who,text]);keep();show(who,text);}
 function page(form2){lines.hidden=form.hidden=form2;bad.textContent="";ask.hidden=form2||!look.lead;leave.hidden=!form2;if(!box.hidden)(form2?person:input).focus();}
 if(look.welcome)show("",look.welcome);talk.lines.forEach(([who,text])=>show(who==="mine"||who==="note"?who:"",String(text)));
 // Details, then language, then the chat.
 function enter(){const who=look.ask&&!talk.known;step.hidden=!who&&Boolean(talk.lang||!look.urdu);swap.hidden=!look.urdu||!step.hidden;if(step.hidden){page(false);lines.scrollTop=lines.scrollHeight;return;}
  lines.hidden=form.hidden=ask.hidden=leave.hidden=true;step.dir="ltr";
  if(who){const f=gate(enter);step.replaceChildren(f);f.start();}
  else{const [a,b,row,first]=languages(v=>{talk.lang=v;keep();build(true);});step.replaceChildren(a,b,row);first.focus();}}
 let hidePhone=()=>{};open.hidden=!look.chat;
 open.addEventListener("click",()=>{box.hidden=false;open.hidden=true;hidePhone(true);enter();});
 const shut=()=>{box.hidden=true;open.hidden=!look.chat;hidePhone(false);step.hidden=true;page(false);open.focus();};
 const openLead=()=>{step.hidden=true;box.hidden=false;open.hidden=true;hidePhone(true);page(true);};x.addEventListener("click",shut);box.addEventListener("keydown",e=>{if(e.key==="Escape")shut();});
 input.addEventListener("keydown",e=>{if(e.key==="Enter"&&!e.shiftKey&&!e.isComposing){e.preventDefault();form.requestSubmit();}});
 form.addEventListener("submit",async e=>{e.preventDefault();const text=input.value.trim();if(busy||!text)return;busy=go.disabled=true;input.value="";add("mine",text);const wait=show("note",t.wait),id=hex();
  let answer=null;
  // The same id is sent again when the server is busy, so a message is never answered twice.
  try{for(let n=0;n<4;n++){answer=await call("send",{id,text,language:tongue==="Urdu"?"Urdu":"English"});if(!answer.busy)break;await new Promise(r=>setTimeout(r,2500));}}catch(_){answer=null;}
  wait.remove();
  // The server forgets the details after a day; the message stays in the box for after the form.
  if(answer?.who){talk.lines.pop();talk.known=false;keep();lines.lastChild.remove();input.value=text;busy=go.disabled=false;enter();return;}
  if(answer?.answer){add("",answer.answer);if(answer.looked?.length){const from=el("p","links");for(const q of answer.looked)from.append(googled(q));lines.append(from);lines.scrollTop=lines.scrollHeight;}}else show("note",answer?.message||t.fail);busy=go.disabled=false;input.focus();});
 askButton.addEventListener("click",()=>page(true));back.addEventListener("click",()=>look.chat?page(false):shut());
 leave.addEventListener("submit",async e=>{e.preventDefault();if(save.disabled)return;bad.textContent="";save.disabled=true;try{const d=await call("leave",{name:person.value,phone:phone.value,agree:tick.checked});if(d.saved){leave.reset();if(look.chat){page(false);add("note",t.thanks);}else{bad.textContent="";bad.append(el("span","ok",t.thanks));}}else bad.textContent=d.message||t.fail;}catch(_){bad.textContent=t.fail;}finally{save.disabled=false;}});
 if(look.voice){
  const phone=el("button","open dial");phone.type="button";phone.setAttribute("aria-label","Talk to our AI assistant");if(!look.chat)phone.style.bottom="20px";
  phone.innerHTML='<svg viewBox="0 0 28 28" aria-hidden="true"><path class="set" fill="currentColor" d="M8.4 3.2c.9 0 1.6.5 1.9 1.3l1.5 3.9c.3.8.1 1.7-.6 2.2L9.3 12a14.500 14.500 0 0 0 6.700 6.700l1.400-1.900c.5-.7 1.400-.9 2.200-.6l3.900 1.500c.8.3 1.300 1 1.300 1.900v2.900c0 1.500-1.300 2.700-2.800 2.500C12.300 23.900 4.100 15.700 3 6a2.500 2.500 0 0 1 2.500-2.800z"/><g fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path class="wave" d="M16.500 7.400a5.600 5.600 0 0 1 4.100 4.100"/><path class="wave" d="M17 2.800a10.200 10.200 0 0 1 8.200 8.200"/></g></svg>';tag(phone,"Talk to us","\u0628\u0627\u062a \u06a9\u0631\u06cc\u06ba");
  const card=el("div","box card");card.hidden=true;card.setAttribute("role","dialog");card.setAttribute("aria-label",look.title);
  const top=el("div","head"),who=el("div"),shutCard=el("button","x","\u00d7"),pane=el("div","pane");shutCard.type="button";shutCard.setAttribute("aria-label","Close");who.append(el("strong","",look.title),el("small","","AI voice assistant"));top.append(who,shutCard);card.append(top,pane);root.append(phone,card);
  let live=null,t2=null;
  const button=(cls,text,fn,lang)=>{const b=el("button",cls,text);b.type="button";if(lang)b.lang=lang;b.addEventListener("click",fn);return b;};
  function choose(){pane.dir="ltr";
   if(!look.urdu){const go=button("go wide","Start call",()=>ring("English"));pane.replaceChildren(el("p","ask2","Talk to our AI assistant"),el("p","small","Google processes your voice, and we keep the text of the call."),go);go.focus();return;}
   const [h1,h2,row,first]=languages(ring),p1=el("p","small","\u0622\u067e \u0627\u06d2 \u0622\u0626\u06cc \u0633\u06d2 \u0628\u0627\u062a \u06a9\u0631\u06cc\u06ba \u06af\u06d2\u06d4 \u0622\u067e \u06a9\u06cc \u0622\u0648\u0627\u0632 \u06af\u0648\u06af\u0644 \u06a9\u06d2 \u0630\u0631\u06cc\u0639\u06d2 \u067e\u0631\u0627\u0633\u06cc\u0633 \u06c1\u0648\u06af\u06cc \u0627\u0648\u0631 \u06af\u0641\u062a\u06af\u0648 \u06a9\u06cc \u062a\u062d\u0631\u06cc\u0631 \u06c1\u0645\u0627\u0631\u06d2 \u067e\u0627\u0633 \u0631\u06c1\u06d2 \u06af\u06cc\u06d4");p1.dir="rtl";p1.lang="ur";
   pane.replaceChildren(h1,h2,row,p1,el("p","small","You will talk to an AI. Google processes your voice, and we keep the text of the call."));first.focus();}
  // First the details, then the language: the call itself must start inside a click.
  function begin(){if(look.ask&&!talk.known){pane.dir="ltr";const f=gate(choose);pane.replaceChildren(f);f.start();}else choose();}
  function finish(language,why){live=null;if(why==="who"){talk.known=false;keep();begin();return;}if(card.hidden||why==="closed"){choose();return;}const note=el("p","state",why==="you"?t2.over:t2[why]||t2.over);note.setAttribute("role","status");const again=button("go wide",t2.again,look.urdu?choose:()=>ring("English"));pane.replaceChildren(note,again);if(look.lead)pane.append(button("plain",t2.lead,()=>{close2();openLead();}));again.focus();}
  function ring(language){t2=spoken[language];pane.dir=language==="Urdu"?"rtl":"ltr";const said=el("p","said"),links=el("div","links"),lead=el("form","mini"),state=el("p","state",t2.ask),time=el("p","time",""),row=el("div","picks"),orb=glow(()=>live?.levels()||{ready:false,you:0,ai:0},()=>({style:look.ball_style,colors:look.ball_colors}));state.setAttribute("role","status");
   const mute=button("pick",t2.mute,()=>{if(live){const m=live.mute();mute.textContent=m?t2.unmute:t2.mute;}}),stop=button("pick stop",t2.end,()=>live?.end());mute.disabled=true;row.append(mute,stop);said.dir="auto";said.hidden=links.hidden=lead.hidden=true;pane.replaceChildren(orb,state,said,links,lead,time,row);orb.start();stop.focus();
   // Filled from what the visitor said; only the visitor sends it.
   function contact(name,number){if(!look.lead)return;const w=words[language==="Urdu"?"ur":"en"],n=el("input"),p=el("input"),bad=el("p","bad"),send=el("button","go wide",w.save);n.type="text";n.maxLength=100;n.value=name.slice(0,100);n.placeholder=w.name;n.setAttribute("aria-label",w.name);p.type="tel";p.dir="ltr";p.maxLength=30;p.value=number.slice(0,30);p.placeholder=w.phone;p.setAttribute("aria-label",w.phone);send.type="submit";bad.setAttribute("role","alert");lead.noValidate=true;
    lead.replaceChildren(n,p,el("p","small",w.agree),bad,send);lead.hidden=false;
    lead.onsubmit=async e=>{e.preventDefault();if(send.disabled)return;send.disabled=true;bad.textContent="";try{const d=await call("leave",{name:n.value,phone:p.value,agree:true});if(d.saved)lead.replaceChildren(el("p","ok",w.thanks));else bad.textContent=d.message||w.fail;}catch(_){bad.textContent=w.fail;}finally{send.disabled=false;}};}
   function pages(found){const seen=new Set();links.replaceChildren();for(const r of found){if(seen.has(r.url)||seen.size>1||!/^https:\/\//.test(r.url))continue;seen.add(r.url);const a=el("a","",r.page.split(" | ")[0]||r.url);a.href=r.url;a.target="_blank";a.rel="noopener";a.dir="auto";links.append(a);}links.hidden=!seen.size;}
   const put=text=>{if(state.textContent!==text)state.textContent=text;};
   startCall(language,{contact,pages,said:(you,ai)=>{const text=(ai||you).trim();said.hidden=!text;said.classList.toggle("you",!ai.trim());said.textContent=text.length>220?"\u2026"+text.slice(-220):text;},control:c=>{live=c;},state:s=>{put(s==="live"?t2.listening:t2.connecting);if(s==="live"){mute.disabled=false;}},
    tick:(left,speaking,muted)=>{put(speaking?t2.speaking:muted?t2.muted:t2.listening);time.textContent=Math.floor(left/60)+":"+String(left%60).padStart(2,"0");},end:why=>finish(language,why)}).catch(()=>finish(language,"mic"));}
  const close2=()=>{card.hidden=true;phone.hidden=false;live?.end();if(look.chat)open.hidden=false;};
  phone.addEventListener("click",()=>{if(!box.hidden)shut();card.hidden=false;phone.hidden=true;open.hidden=true;begin();});
  shutCard.addEventListener("click",()=>{close2();phone.focus();});card.addEventListener("keydown",e=>{if(e.key==="Escape"){close2();phone.focus();}});
  hidePhone=v=>{phone.hidden=v;};
 }
 if(opened&&look.chat){box.hidden=false;open.hidden=true;hidePhone(true);enter();}
}
// Browsers keep this file for a long time. "hello" is never kept, so it names the version to use.
const start=()=>call("hello").then(d=>{const from=new URL(me.src);if(d.version&&!from.searchParams.has("v")){from.searchParams.set("v",d.version);const next=el("script");next.src=from.href;next.dataset.key=key;window.AbenextEngageChat=false;document.head.append(next);return;}look=d;build(false);}).catch(()=>{});
document.body?start():addEventListener("DOMContentLoaded",start);
})();
