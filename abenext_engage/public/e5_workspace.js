(() => {
  "use strict";
  const root=document.getElementById("e5-workspace");
  if(!root)return;
  const id=key=>document.getElementById(key),status=id("e5-status");
  const csrf=document.querySelector('meta[name="engage-csrf"]').content;
  const labels={providers:"Provider drafts",agents:"Agent drafts",contacts:"Preview contacts",reviews:"Manual call reviews",commitments:"Commitments",followups:"Follow-ups",rules:"Automation rules",knowledge:"Knowledge sources",chat:"Saved preview chat exchanges"};
  async function api(method,params={},post=false){
    let url="/api/method/abenext_engage.e5_api."+method;
    const opts={credentials:"same-origin",cache:"no-store",headers:{"Accept":"application/json"}};
    if(post){opts.method="POST";opts.headers["Content-Type"]="application/json";opts.headers["X-Frappe-CSRF-Token"]=csrf;opts.body=JSON.stringify(params);}
    else if(Object.keys(params).length)url+="?"+new URLSearchParams(params);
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
  if(root.dataset.e5Page!=="plans"){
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
        status.textContent=result.start+" to "+result.end+" · Site timezone: "+result.timezone+" · Preview records";
        if(root.dataset.e5Page==="billing")window.dispatchEvent(new CustomEvent("engage-usage-range",{detail:{start:result.start,end:result.end}}));
      }catch(_){if(token===request)status.textContent="Report unavailable. Verify date range, schema and application workers.";}
      finally{if(token===request){id("e5-refresh").disabled=false;id("e5-refresh").removeAttribute("aria-busy");}}
    }
    id("e5-refresh").addEventListener("click",()=>report());report(true);return;
  }
  const form=id("e5-form"),dialog=id("e5-dialog");
  const fields={plan_name:id("e5-name"),voice_minutes:id("e5-minutes"),chat_exchanges:id("e5-chats"),currency_code:id("e5-currency"),monthly_price:id("e5-price"),status:id("e5-plan-status")};
  let plans=[],loaded=false,busy=false,selected=null,truncated=false;
  function render(){
    const q=id("e5-search").value.trim().toLowerCase();
    const matches=plans.filter(p=>[p.plan_name,p.currency_code,p.status].some(v=>String(v||"").toLowerCase().includes(q)));
    id("e5-rows").replaceChildren();
    matches.forEach(p=>{
      const tr=row([p.plan_name,p.voice_minutes,p.chat_exchanges,p.currency_code+" "+p.monthly_price,p.status]);
      const td=document.createElement("td"),button=document.createElement("button");
      button.type="button";button.className="studio-reset provider-dismiss";button.textContent="Edit";button.disabled=!loaded||!csrf||busy;
      button.addEventListener("click",()=>open(p));td.append(button);tr.append(td);
    });
    if(!matches.length){const tr=document.createElement("tr"),td=document.createElement("td");td.colSpan=6;td.textContent=loaded?"No matching scenarios.":"Plan drafts unavailable.";tr.append(td);id("e5-rows").append(tr);}
    status.textContent=loaded?matches.length+" of "+plans.length+" scenarios"+(truncated?" (latest 100 only)":""):"Plan drafts unavailable. Verify schema and workers.";
    id("e5-new").disabled=!loaded||!csrf||busy;
  }
  async function refresh(){
    const result=await api("list_plans");
    if(!Array.isArray(result?.rows))throw Error("Invalid response");
    plans=result.rows;truncated=Boolean(result.truncated);loaded=true;render();
  }
  function open(record=null){
    if(!loaded||!csrf||busy)return;
    selected=record;form.reset();
    if(record)Object.keys(fields).forEach(k=>fields[k].value=record[k]??"");
    id("e5-form-title").textContent=record?"Edit plan scenario":"New plan scenario";
    id("e5-message").textContent="";id("e5-save").disabled=false;dialog.showModal();
  }
  id("e5-new").addEventListener("click",()=>open());
  id("e5-search").addEventListener("input",render);
  dialog.addEventListener("cancel",e=>{if(busy)e.preventDefault();});
  dialog.addEventListener("submit",e=>{if(busy&&e.target!==form)e.preventDefault();});
  form.addEventListener("submit",async e=>{
    e.preventDefault();if(busy||!loaded||!csrf||!form.reportValidity())return;
    const payload={values:Object.fromEntries(Object.entries(fields).map(([k,v])=>[k,v.value]))};
    if(selected){payload.name=selected.name;payload.expected_modified=selected.modified;}
    busy=true;id("e5-save").setAttribute("aria-busy","true");id("e5-save").disabled=true;id("e5-message").textContent="Saving draft…";
    try{
      const result=await api("save_plan",payload,true);if(!result?.name)throw Error("Unconfirmed");
      try{await refresh();dialog.close();}catch(_){loaded=false;id("e5-message").textContent="Saved. Reload to refresh.";}
    }catch(_){loaded=false;id("e5-message").textContent="Save not confirmed. Reload and check before retrying.";}
    finally{id("e5-save").removeAttribute("aria-busy");busy=false;id("e5-save").disabled=!loaded;render();}
  });
  refresh().catch(()=>{loaded=false;render();});
})();
