(() => {
  "use strict";
  const id=k=>document.getElementById(k);
  if(!id("test-usage-meter"))return;
  let request=0;
  async function api(method,params){
    let path="/api/method/abenext_engage.usage_api."+method;
    const opts={credentials:"same-origin",cache:"no-store",headers:{"Accept":"application/json"}};
    if(Object.keys(params).length)path+="?"+new URLSearchParams(params);
    const response=await fetch(path,opts),data=await response.json();
    if(!response.ok||data.exc||data.exception||!("message" in data))throw Error("Unavailable");
    return data.message;
  }
  function metric(parent,label,value){const item=document.createElement("div"),name=document.createElement("span"),number=document.createElement("strong");name.textContent=label;number.textContent=value??"Unknown";item.append(name,number);parent.append(item);}
  async function refresh(params={}){
    const token=++request,root=id("usage-metrics"),status=id("usage-status");
    root.replaceChildren();status.textContent="Loading usage…";
    try{
      const data=await api("report",params);
      if(token!==request)return;
      if(!data.available){status.textContent=data.reason;return;}
      status.textContent=data.start+" to "+data.end+" · "+data.timezone+"";
      for(const [label,value] of [
        ...(data.voice_scope===false?[]:[["Recorded voice minutes",data.voice_minutes],["Calls with duration",data.duration_records+" / "+data.call_records],
        ["Telephone AI input tokens",data.call_input_tokens],["Telephone AI output tokens",data.call_output_tokens],
        ["Calls with AI usage recorded",data.call_usage_records+" / "+data.call_records],
        ["AI responses on calls",data.call_reported_responses],
        ["Responses without usage",data.call_missing_response_counts],
        ["Calls with unknown responses",data.call_unknown_response_records]]),
        ["Chat input tokens",data.chat_input_tokens],["Chat output tokens",data.chat_output_tokens],
        ["AI chats with usage recorded",data.chat_usage_records+" / "+data.chat_records]])metric(root,label,value);
    }catch(_){if(token===request)status.textContent="Usage unavailable.";}
  }
  window.addEventListener("engage-usage-range",e=>refresh(e.detail));
  const start=id("e5-start").value,end=id("e5-end").value;
  refresh(start&&end?{start,end}:{});
})();
