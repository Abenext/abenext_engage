(() => {
  "use strict";
  const id=k=>document.getElementById(k);
  if(!id("execution-monitor"))return;
  const csrf=document.querySelector('meta[name="engage-csrf"]')?.content,status=id("exec-status"),body=id("exec-rows"),refreshButton=id("exec-refresh");
  let busy=false,loaded=false,rows=[],labels={};
  async function api(module,method,params={},post=false){
    let url="/api/method/abenext_engage."+module+"."+method;
    const opts={credentials:"same-origin",cache:"no-store",headers:{"Accept":"application/json"}};
    if(post){opts.method="POST";opts.headers["Content-Type"]="application/json";opts.headers["X-Frappe-CSRF-Token"]=csrf;opts.body=JSON.stringify(params);}
    else if(Object.keys(params).length)url+="?"+new URLSearchParams(params);
    const response=await fetch(url,opts),data=await response.json();
    if(!response.ok||data.exc||data.exception||!("message" in data))throw Error("Unavailable");
    return data.message;
  }
  // Shown in the time of the person looking at the list.
  function localTime(value){
    const d=new Date(String(value||"").replace(/(\.\d{3})\d+/,"$1"));if(isNaN(d))return "—";
    const two=n=>String(n).padStart(2,"0");return d.getFullYear()+"-"+two(d.getMonth()+1)+"-"+two(d.getDate())+" "+two(d.getHours())+":"+two(d.getMinutes());
  }
  function render(){
    body.replaceChildren();
    for(const row of rows){
      const tr=document.createElement("tr");
      for(const value of [labels[row.follow_up]||row.follow_up,"Callback",localTime(row.scheduled_utc),row.state==="Blocked"&&["No answer","Busy"].includes(row.last_outcome)?"Not answered":row.state,row.attempts,row.reason||row.last_outcome]){
        const td=document.createElement("td");td.textContent=value??"—";tr.append(td);
      }
      const actions=document.createElement("td");
      if(["Scheduled","Retry scheduled"].includes(row.state)){
        const b=document.createElement("button");b.type="button";b.className="studio-reset";b.textContent="Cancel";b.disabled=busy||!loaded||!csrf;
        b.addEventListener("click",()=>cancel(row));actions.append(b);
      }
      tr.append(actions);body.append(tr);
    }
    if(!rows.length){const tr=document.createElement("tr"),td=document.createElement("td");td.colSpan=7;td.textContent=loaded?"No scheduled callbacks.":"Callbacks unavailable. Refresh the list.";tr.append(td);body.append(tr);}
    refreshButton.disabled=busy;
  }
  async function refresh(){
    const [live,follow]=await Promise.all([api("execution_api","list_callbacks"),api("e2_api","list_records",{kind:"followups"})]);
    rows=live.rows||[];loaded=true;labels=Object.fromEntries(follow.rows.map(x=>[x.name,x.subject]));
    status.textContent=rows.length+" callbacks"+(live.truncated?" · first 100":"")+(live.enabled===true?"":" · Calling is not enabled on this site, so nothing will be dialled.");
    render();
  }
  async function cancel(row){
    if(busy||!loaded||!csrf||!await window.EngageNotice.confirm("Cancel this callback?"))return;
    busy=true;render();status.textContent="Cancelling…";
    try{await api("execution_api","cancel_callback",{name:row.name,expected_modified:row.modified},true);await refresh();}
    catch(_){loaded=false;status.textContent="Cancellation not confirmed. Refresh and check before trying again.";}
    finally{busy=false;render();}
  }
  const load=()=>refresh().catch(()=>{loaded=false;rows=[];status.textContent="Callbacks unavailable.";render();});
  refreshButton.addEventListener("click",load);load();
})();
