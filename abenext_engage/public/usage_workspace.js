(() => {
  "use strict";
  const id=k=>document.getElementById(k);
  if(!id("test-usage-meter"))return;
  const csrf=document.querySelector('meta[name="engage-csrf"]')?.content;
  let request=0,busy=false;
  async function api(method,params,post=false){
    let path="/api/method/abenext_engage.usage_api."+method;
    const opts={credentials:"same-origin",cache:"no-store",headers:{"Accept":"application/json"}};
    if(post){opts.method="POST";opts.headers["Content-Type"]="application/json";opts.headers["X-Frappe-CSRF-Token"]=csrf;opts.body=JSON.stringify(params);}
    else if(Object.keys(params).length)path+="?"+new URLSearchParams(params);
    const response=await fetch(path,opts),data=await response.json();
    if(!response.ok||data.exc||data.exception||!("message" in data))throw Error("Unavailable");
    return data.message;
  }
  function metric(parent,label,value){const item=document.createElement("div"),name=document.createElement("span"),number=document.createElement("strong");name.textContent=label;number.textContent=value??"Unknown";item.append(name,number);parent.append(item);}
  async function refresh(params={}){
    const token=++request,root=id("usage-metrics"),status=id("usage-status");
    root.replaceChildren();status.textContent="Loading observed usage…";
    try{
      const data=await api("report",params);
      if(token!==request)return;
      if(!data.available){status.textContent=data.reason;return;}
      status.textContent=data.start+" to "+data.end+" · "+data.timezone+" · Partial usage evidence, not billing totals";
      for(const [label,value] of [
        ...(data.voice_scope===false?[]:[["Recorded voice minutes",data.voice_minutes],["Calls with duration",data.duration_records+" / "+data.call_records],
        ["Telephone AI input tokens",data.call_input_tokens],["Telephone AI output tokens",data.call_output_tokens],
        ["Telephone logs with token evidence",data.call_usage_records+" / "+data.call_records],
        ["Observed telephone AI responses",data.call_reported_responses],
        ["Responses missing usage (known)",data.call_missing_response_counts],
        ["Call logs with unknown response count",data.call_unknown_response_records]]),
        ["Chat input tokens",data.chat_input_tokens],["Chat output tokens",data.chat_output_tokens],
        ["AI chats with token evidence",data.chat_usage_records+" / "+data.chat_records]])metric(root,label,value);
    }catch(_){if(token===request)status.textContent="Observed usage unavailable.";}
  }
  window.addEventListener("engage-usage-range",e=>refresh(e.detail));
  const start=id("e5-start").value,end=id("e5-end").value;
  refresh(start&&end?{start,end}:{});
  const form=id("cost-form"),button=id("cost-calculate");
  button.disabled=!csrf;
  form.addEventListener("submit",async e=>{
    e.preventDefault();if(busy||!csrf||!form.reportValidity())return;
    const params=Object.fromEntries(Object.entries({currency:"cost-currency",voice_minutes:"cost-minutes",voice_rate:"cost-voice-rate",input_tokens:"cost-input",input_rate:"cost-input-rate",output_tokens:"cost-output",output_rate:"cost-output-rate"}).map(([key,el])=>[key,id(el).value]));
    busy=true;button.disabled=true;button.setAttribute("aria-busy","true");id("cost-results").replaceChildren();id("cost-status").textContent="Calculating scenario…";
    try{
      const result=await api("cost_scenario",params,true);
      for(const [label,key] of [["Voice estimate","voice_estimate"],["Input estimate","input_estimate"],["Output estimate","output_estimate"],["Total estimate","total_estimate"]])metric(id("cost-results"),label,result.currency+" "+result[key]);
      id("cost-status").textContent="Illustrative only · no charge or invoice created";
    }catch(_){id("cost-status").textContent="Calculation unavailable. Check nonnegative quantities and rates.";}
    finally{button.removeAttribute("aria-busy");busy=false;button.disabled=!csrf;}
  });
  form.addEventListener("input",()=>{if(!busy){id("cost-results").replaceChildren();id("cost-status").textContent="Calculate again for updated inputs.";}});
})();
