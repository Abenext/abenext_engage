(() => {
"use strict";
const id=x=>document.getElementById(x);
function wrap(name,number,open){
 const panel=id(name);if(!panel||panel.hidden||panel.dataset.engageWrapped)return;
 const heading=panel.querySelector(":scope > h3");if(!heading)return;
 const title=heading.textContent,details=document.createElement("details"),summary=document.createElement("summary"),marker=document.createElement("span"),body=document.createElement("div");
 details.className="engage-inline-step";marker.className="engage-step-marker";marker.textContent=number;marker.setAttribute("aria-hidden","true");
 summary.append(marker,document.createTextNode(title));body.className="engage-inline-step-body";panel.before(details);details.append(summary,body);body.append(panel);
 panel.dataset.engageWrapped="1";heading.classList.add("engage-step-original-heading");details.open=open;
}
function init(){
 // Keep the original nodes, IDs, permission gates and event listeners.
 // Live configuration, active call and emergency stop stay visible.
 [["studio-local-mic",1,true],["studio-common-test",2,false],["studio-turn",3,false],["studio-gui-check",4,false],["studio-speech-lab",5,false],["chat-channels",1,true],["ai-chat-test",2,false]].forEach(x=>wrap(...x));
}
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init,{once:true});else init();
})();
