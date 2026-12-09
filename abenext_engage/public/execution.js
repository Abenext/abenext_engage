(() => {
  "use strict";
  const id=k=>document.getElementById(k);
  if(!id("execution-monitor"))return;
  const csrf=document.querySelector('meta[name="engage-csrf"]')?.content,status=id("exec-status"),body=id("exec-rows");
  let enabled=false,liveEnabled=false,busy=false,loaded=false,rows=[],labels={},rules=[];
  async function api(module,method,params={},post=false){
    let url="/api/method/abenext_engage."+module+"."+method;
    const opts={credentials:"same-origin",cache:"no-store",headers:{"Accept":"application/json"}};
    if(post){opts.method="POST";opts.headers["Content-Type"]="application/json";opts.headers["X-Frappe-CSRF-Token"]=csrf;opts.body=JSON.stringify(params);}
    else if(Object.keys(params).length)url+="?"+new URLSearchParams(params);
    const response=await fetch(url,opts),data=await response.json();
    if(!response.ok||data.exc||data.exception||!("message" in data))throw Error("Unavailable");
    return data.message;
  }
  function render(){
    body.replaceChildren();
    for(const row of rows){
      const tr=document.createElement("tr");
      for(const value of [labels[row.follow_up]||row.follow_up,row.mode==="Approved callback"?"Live callback":row.action_type+" (simulation)",row.scheduled_utc,row.state,row.attempts,row.last_outcome+" · "+row.reason]){
        const td=document.createElement("td");td.textContent=value??"—";tr.append(td);
      }
      const actions=document.createElement("td");
      const button=(label,fn)=>{const b=document.createElement("button");b.type="button";b.className="studio-reset";b.textContent=label;b.disabled=busy||!loaded||!csrf;b.addEventListener("click",fn);actions.append(b);};
      if(row.mode!=="Approved callback"&&row.state==="Awaiting outcome"){
        const select=document.createElement("select");
        select.setAttribute("aria-label","Preview outcome");
        select.add(new Option("Select outcome",""));
        ["Completed","No answer","Busy","Failed","Uncertain","Declined","Cancelled"].forEach(v=>select.add(new Option(v,v)));
        select.disabled=busy||!loaded||!csrf;actions.append(select);
        button("Record",()=>{if(select.value)mutate("record_outcome",{name:row.name,outcome:select.value,expected_modified:row.modified});});
      }
      if(row.mode==="Approved callback"){
        if(["Scheduled","Retry scheduled"].includes(row.state))button("Cancel",()=>mutate("cancel_callback",{name:row.name,expected_modified:row.modified}));
      }else if(!["Completed","Blocked","Cancelled"].includes(row.state))button("Cancel",()=>mutate("cancel",{name:row.name,expected_modified:row.modified}));
      tr.append(actions);body.append(tr);
    }
    if(!rows.length){const tr=document.createElement("tr"),td=document.createElement("td");td.colSpan=7;td.textContent=enabled||liveEnabled?"No execution records.":"No approved callbacks. Execution is locked.";tr.append(td);body.append(tr);}
    id("exec-controls").hidden=!enabled;id("exec-add").disabled=busy||!loaded||!csrf||!id("exec-follow").value||!id("exec-rule").value;
    id("exec-run").disabled=busy||!loaded||!csrf;id("exec-refresh").disabled=busy;
  }
  async function refresh(){
    const [data,live]=await Promise.all([api("execution_api","list_jobs"),api("execution_api","list_callbacks")]);
    enabled=data.enabled===true;liveEnabled=live.enabled===true;rows=[...(data.rows||[]),...(live.rows||[])];loaded=true;
    if(enabled){
      const [f,r]=await Promise.all([api("e2_api","list_records",{kind:"followups"}),api("e3_api","list_rules")]);
      labels=Object.fromEntries(f.rows.map(x=>[x.name,x.subject]));
      rules=r.rows.filter(x=>x.status==="Draft");
      const fill=(el,entries)=>{const old=el.value;el.replaceChildren(new Option("Select",""));entries.forEach(([v,l])=>el.add(new Option(l,v)));el.value=old;};
      fill(id("exec-follow"),f.rows.filter(x=>x.status==="Pending").map(x=>[x.name,x.subject]));
      fill(id("exec-rule"),rules.map(x=>[x.name,x.rule_name+" — "+x.action_type]));
      status.textContent=rows.length+" simulation records"+(data.truncated?" · first 100":"")+(f.truncated||r.truncated?" · source lists limited to latest 100":"");
    }else {
      const f=await api("e2_api","list_records",{kind:"followups"});
      labels=Object.fromEntries(f.rows.map(x=>[x.name,x.subject]));
      status.textContent=(liveEnabled?"Approved callbacks enabled. Authorize each job in Follow-up Queue.":"Live callback dispatch disabled.")+" "+rows.length+" execution records"+(live.truncated?" · first 100":"");
    }
    render();
  }
  async function mutate(method,params={}){
    if(busy||!loaded||(!enabled&&method!=="cancel_callback")||!csrf)return;
    if(method==="cancel_callback"&&!await window.EngageNotice.confirm("Cancel this not-yet-dispatched callback?"))return;
    busy=true;render();status.textContent="Processing…";
    try{await api("execution_api",method,params,true);await refresh();}
    catch(_){loaded=false;status.textContent="Result not confirmed. Refresh and review before retrying.";}
    finally{busy=false;render();}
  }
  id("exec-follow").addEventListener("change",render);id("exec-rule").addEventListener("change",render);
  id("exec-form").addEventListener("submit",e=>{e.preventDefault();if(!id("exec-add").disabled)mutate("enqueue",{follow_up:id("exec-follow").value,rule:id("exec-rule").value});});
  id("exec-run").addEventListener("click",()=>mutate("run_due"));
  id("exec-refresh").addEventListener("click",()=>refresh().catch(()=>{loaded=false;status.textContent="Refresh unavailable.";render();}));
  refresh().catch(()=>{loaded=false;status.textContent="Execution schema or workers unavailable.";render();});
})();
