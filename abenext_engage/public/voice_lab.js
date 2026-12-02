(() => {
  "use strict";
function testState(button,state,label){if(state)button.dataset.testState=state;else delete button.dataset.testState;button.textContent=label;button.setAttribute("aria-busy",String(state==="working"));}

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
    const run=++generation;starting=true;start.disabled=true;testState(start,"working","Checking Microphone…");discard();status.textContent="Requesting microphone permission…";
    try{
      const captured=await navigator.mediaDevices.getUserMedia({audio:true,video:false});
      if(run!==generation){captured.getTracks().forEach(t=>t.stop());return;}
      stream=captured;recorder=new MediaRecorder(stream);
      let parts=[],size=0,oversize=false;
      recorder.ondataavailable=e=>{size+=e.data.size;if(size>2*1024*1024){oversize=true;parts=[];stopRecord();}else if(e.data.size&&!oversize)parts.push(e.data);};
      recorder.onerror=()=>{generation++;release();testState(start,"error","Microphone Check Failed");status.textContent="Microphone recording failed.";};
      recorder.onstop=()=>{
        if(run!==generation)return;
        release();recorder=null;
        if(oversize||!parts.length){testState(start,"error","Microphone Check Failed");status.textContent="No usable local audio captured.";return;}
        const blob=new Blob(parts,{type:parts[0].type||"audio/webm"});
        url=URL.createObjectURL(blob);player.src=url;player.hidden=false;clear.disabled=false;
        testState(start,"success","Recording Ready · Retest");status.textContent="Local recording ready. Press play to check your speaker.";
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
    }catch(_){release();testState(start,"error","Microphone Check Failed");status.textContent="Microphone unavailable or permission denied.";}
    finally{starting=false;start.disabled=Boolean(stream)||!window.isSecureContext||!navigator.mediaDevices?.getUserMedia||!window.MediaRecorder;}
  });
  stop.addEventListener("click",stopRecord);clear.addEventListener("click",()=>{discard();testState(start,"","Check Microphone");status.textContent="Local audio discarded.";});
  window.addEventListener("pagehide",()=>{generation++;stopRecord();discard();});
})();
