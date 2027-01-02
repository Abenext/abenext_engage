(() => {
  "use strict";
  const root=document.getElementById("e5-workspace");
  if(!root)return;
  const id=key=>document.getElementById(key),status=id("e5-status");
  const labels={providers:"Voice providers",agents:"AI agents",contacts:"Contacts",reviews:"Call reviews",followups:"Follow-ups",rules:"Automation rules",knowledge:"Knowledge sources",chat:"Chat questions"};
  async function api(method,params={}){
    let url="/api/method/abenext_engage.e5_api."+method;
    const opts={credentials:"same-origin",cache:"no-store",headers:{"Accept":"application/json"}};
    if(Object.keys(params).length)url+="?"+new URLSearchParams(params);
    const response=await fetch(url,opts),result=await response.json();
    if(!response.ok||result.exc||result.exception||!("message" in result))throw Error("Request failed");
    return result.message;
  }
  function row(values){
    const tr=document.createElement("tr");
    values.forEach(v=>{const td=document.createElement("td");td.textContent=v??"Unavailable";tr.append(td);});
    id("e5-rows").append(tr);return tr;
  }
  function metric(label,value){
    const div=document.createElement("div"),span=document.createElement("span"),strong=document.createElement("strong");
    span.textContent=label;strong.textContent=value??"Unavailable";div.append(span,strong);id("e5-metrics").append(div);
  }
  let request=0;
  async function report(initial=false){
    const token=++request,start=id("e5-start").value,end=id("e5-end").value;
    if(!initial&&(!start||!end||start>end)){status.textContent="Select a valid date range.";return;}
    id("e5-refresh").disabled=true;id("e5-refresh").setAttribute("aria-busy","true");status.textContent="Loading report…";
    id("e5-metrics").replaceChildren();if(id("e5-rows"))id("e5-rows").replaceChildren();
    try{
      const result=await api("report",initial?{}:{start,end});
      if(token!==request)return;
      if(!result?.groups)throw Error("Invalid report");
      id("e5-start").value=result.start;id("e5-end").value=result.end;
      const keys=root.dataset.e5Page==="billing"?["chat","reviews","providers","agents"]:Object.keys(labels);
      keys.forEach(k=>metric(labels[k],result.groups[k]?.total));
      if(id("e5-rows"))Object.keys(labels).forEach(k=>{
        const group=result.groups[k];
        if(!group||group.total==null){row([labels[k],"Unavailable",null]);return;}
        row([labels[k],"Total",group.total]);
        Object.entries(group.breakdown||{}).forEach(([category,count])=>row([labels[k],category,count]));
      });
      status.textContent=result.start+" to "+result.end+" · Site timezone: "+result.timezone;
      if(root.dataset.e5Page==="billing")window.dispatchEvent(new CustomEvent("engage-usage-range",{detail:{start:result.start,end:result.end}}));
    }catch(_){if(token===request)status.textContent="Report unavailable. Check the dates and try again.";}
    finally{if(token===request){id("e5-refresh").disabled=false;id("e5-refresh").removeAttribute("aria-busy");}}
  }
  id("e5-refresh").addEventListener("click",()=>report());report(true);
})();
