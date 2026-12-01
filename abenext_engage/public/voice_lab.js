(() => {
  "use strict";
  const id=key=>document.getElementById(key);
  if(!id("studio-local-mic"))return;
  const start=id("mic-start"),stop=id("mic-stop"),clear=id("mic-clear"),player=id("mic-playback"),status=id("mic-status");
  let stream=null,recorder=null,context=null,frame=0,timer=0,url=null,generation=0,starting=false;
  function discard(){
    player.pause();player.removeAttribute("src");player.load();player.hidden=true;
    if(url)URL.revokeObjectURL(url);url=null;clear.disabled=true;
  }
  function release(){
    clearTimeout(timer);cancelAnimationFrame(frame);
    if(stream)stream.getTracks().forEach(t=>t.stop());stream=null;
    if(context){context.close().catch(()=>{});context=null;}
    id("mic-level").value=0;stop.disabled=true;start.disabled=starting||!navigator.mediaDevices?.getUserMedia||!window.MediaRecorder;
  }
  function stopRecord(){if(recorder&&recorder.state!=="inactive")recorder.stop();release();}
  start.disabled=!window.isSecureContext||!navigator.mediaDevices?.getUserMedia||!window.MediaRecorder;
  if(start.disabled)status.textContent="Microphone capture requires HTTPS and a supported browser.";
  start.addEventListener("click",async()=>{
    if(starting||stream||!window.isSecureContext)return;
    const run=++generation;starting=true;start.disabled=true;discard();status.textContent="Requesting microphone permission…";
    try{
      const captured=await navigator.mediaDevices.getUserMedia({audio:true,video:false});
      if(run!==generation){captured.getTracks().forEach(t=>t.stop());return;}
      stream=captured;recorder=new MediaRecorder(stream);
      let parts=[],size=0,oversize=false;
      recorder.ondataavailable=e=>{size+=e.data.size;if(size>2*1024*1024){oversize=true;parts=[];stopRecord();}else if(e.data.size&&!oversize)parts.push(e.data);};
      recorder.onerror=()=>{generation++;release();status.textContent="Microphone recording failed.";};
      recorder.onstop=()=>{
        if(run!==generation)return;
        release();recorder=null;
        if(oversize||!parts.length){status.textContent="No usable local audio captured.";return;}
        const blob=new Blob(parts,{type:parts[0].type||"audio/webm"});
        url=URL.createObjectURL(blob);player.src=url;player.hidden=false;clear.disabled=false;
        status.textContent="Local recording ready. Press play to check your speaker.";
      };
      recorder.start(250);stop.disabled=false;status.textContent="Recording locally — maximum eight seconds.";
      timer=setTimeout(stopRecord,8000);
      try{
        const AC=window.AudioContext||window.webkitAudioContext;
        if(AC){
          context=new AC();const analyser=context.createAnalyser();analyser.fftSize=256;
          context.createMediaStreamSource(stream).connect(analyser);const samples=new Float32Array(analyser.fftSize);
          function meter(){if(!stream||run!==generation)return;analyser.getFloatTimeDomainData(samples);id("mic-level").value=Math.min(1,Math.sqrt(samples.reduce((sum,x)=>sum+x*x,0)/samples.length)*4);frame=requestAnimationFrame(meter);}
          meter();
        }
      }catch(_){/* Meter optional; recording remains local. */}
    }catch(_){release();status.textContent="Microphone unavailable or permission denied.";}
    finally{starting=false;start.disabled=Boolean(stream)||!window.isSecureContext||!navigator.mediaDevices?.getUserMedia||!window.MediaRecorder;}
  });
  stop.addEventListener("click",stopRecord);clear.addEventListener("click",()=>{discard();status.textContent="Local audio discarded.";});
  const csrf=document.querySelector('meta[name="engage-csrf"]')?.content;
  const test=id("voice-test"),consent=id("voice-consent"),result=id("voice-result"),cap=id("voice-capability"),discardAI=id("voice-discard");
  let ready=false,busy=false,aiUrls=[];
  function clearAI(){for(const n of [1,2]){const audio=id("voice-turn-"+n);audio.pause();audio.removeAttribute("src");audio.load();}aiUrls.forEach(u=>URL.revokeObjectURL(u));aiUrls=[];id("voice-turns").hidden=true;discardAI.disabled=true;}
  function sync(){test.disabled=!ready||busy||!csrf||!consent.checked;}
  async function api(method,payload){
    const opts={credentials:"same-origin",cache:"no-store",headers:{"Accept":"application/json"}};
    if(payload){opts.method="POST";opts.headers["Content-Type"]="application/json";opts.headers["X-Frappe-CSRF-Token"]=csrf;opts.body=JSON.stringify(payload);}
    const response=await fetch("/api/method/abenext_engage.voice_preview_api."+method,opts),data=await response.json();
    if(!response.ok||data.exc||data.exception||!("message" in data))throw Error("Unavailable");
    return data.message;
  }
  api("capability").then(data=>{
    ready=data.enabled===true&&data.configured===true&&data.armed===true;
    cap.textContent=(data.settings?.realtime_model||"Unknown model")+" · "+(data.settings?.voice||"Unknown voice")+" · "+(ready?"One request authorized":!data.enabled?"Locked on this site":!data.configured?"Provider key not configured":"Operator authorization required");
    if(data.reason)cap.textContent=data.reason;
    id("voice-consent-wrap").hidden=!ready;
  }).catch(()=>{cap.textContent="AI connection capability unavailable.";}).finally(sync);
  consent.addEventListener("change",sync);
  discardAI.addEventListener("click",()=>{clearAI();result.textContent="Audio discarded from this page.";});
  test.addEventListener("click",async()=>{
    if(test.disabled)return;busy=true;ready=false;sync();clearAI();result.textContent="Running authorized scripted voice check…";
    try{
      const data=await api("run_preview",{language:id("voice-test-language").value,confirmation:"AUTHORIZED_SYNTHETIC_AUDIO_TEST"});
      if(!data.verified||!Array.isArray(data.turns)||data.turns.length!==2){result.textContent=data.reason||"Voice response not confirmed.";return;}
      data.turns.forEach((encoded,i)=>{
        const bytes=Uint8Array.from(atob(encoded),c=>c.charCodeAt(0));
        const objectUrl=URL.createObjectURL(new Blob([bytes],{type:"audio/wav"}));aiUrls.push(objectUrl);id("voice-turn-"+(i+1)).src=objectUrl;
      });
      id("voice-turns").hidden=false;discardAI.disabled=false;
      result.textContent="Two responses received. Play both and verify quality. Reload only after an operator authorizes another request.";
    }catch(_){clearAI();result.textContent="Response not confirmed. Check provider charges before rearming.";}
    finally{busy=false;consent.checked=false;id("voice-consent-wrap").hidden=true;sync();}
  });
  window.addEventListener("pagehide",()=>{generation++;stopRecord();discard();clearAI();});
})();
