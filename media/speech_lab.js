(() => {
  "use strict";
  const id=k=>document.getElementById(k), consent=id("consent"), connect=id("connect"), speak=id("speak"), send=id("send"), stop=id("stop"), state=id("state");
  let token=location.hash.slice(1);
  history.replaceState(null,"","/");
  let ws=null,ctx=null,stream=null,processor=null,source=null,muted=null,timer=0,phase="new",sent=0,remaining=3,next=0,playing=new Set(),ended=false;
  const MAX=384000, MIN=12000;
  function text(message){state.textContent=message;}
  function control(kind){if(ws?.readyState!==WebSocket.OPEN)throw Error("Disconnected");ws.send(JSON.stringify({type:kind}));}
  function sync(){connect.disabled=phase!=="new"||!consent.checked||!token;speak.disabled=phase!=="idle"||remaining<1||playing.size>0;send.disabled=phase!=="recording"||sent<MIN;stop.disabled=phase==="new"||phase==="closed";}
  function releaseMic(){clearTimeout(timer);if(processor){processor.onaudioprocess=null;processor.disconnect();processor=null;}if(source){source.disconnect();source=null;}if(muted){muted.disconnect();muted=null;}if(stream){stream.getTracks().forEach(t=>t.stop());stream=null;}id("level").value=0;}
  function clearOutput(){for(const node of playing){try{node.stop();}catch(_){}}playing.clear();next=0;}
  function finish(message,drop=true){ended=true;phase="closed";releaseMic();if(drop)clearOutput();if(ws&&ws.readyState<2)ws.close();text(message);sync();}
  function commit(){if(phase!=="recording")return;releaseMic();if(sent<MIN){finish("Too little audio. Session ended.");return;}phase="responding";id("latency").textContent="—";try{control("commit");text("Waiting for AI voice…");}catch(_){finish("Connection lost.");}sync();}
  function playback(buffer){
    if(ended||phase==="stopping"||phase!=="responding"||!buffer.byteLength||buffer.byteLength%2)return;
    const view=new DataView(buffer),audio=ctx.createBuffer(1,buffer.byteLength/2,24000),out=audio.getChannelData(0);
    for(let i=0;i<out.length;i++)out[i]=view.getInt16(i*2,true)/32768;
    const node=ctx.createBufferSource();node.buffer=audio;node.connect(ctx.destination);
    next=Math.max(ctx.currentTime+0.035,next);node.start(next);next+=audio.duration;playing.add(node);
    node.onended=()=>{playing.delete(node);sync();if(!playing.size&&phase==="closed")ctx.close().catch(()=>{});};
  }
  consent.addEventListener("change",sync);sync();
  connect.addEventListener("click",async()=>{
    if(connect.disabled)return;
    phase="connecting";sync();
    try{
      const AC=window.AudioContext||window.webkitAudioContext;
      ctx=new AC({sampleRate:24000});await ctx.resume();
      if(ended)return;
      if(ctx.sampleRate!==24000)throw Error("Unsupported audio rate");
      ws=new WebSocket("ws://127.0.0.1:8766/ws");ws.binaryType="arraybuffer";
      ws.onopen=()=>{if(ended){ws.close();return;}ws.send(JSON.stringify({token,consent:true}));token="";};
      ws.onmessage=e=>{
        try{
          if(e.data instanceof ArrayBuffer){playback(e.data);return;}
          const data=JSON.parse(e.data);
          if(data.type==="ready"){phase="idle";remaining=data.max_turns;text("Ready. Start speaking.");}
          else if(data.type==="latency"){id("latency").textContent=data.milliseconds+" ms";}
          else if(data.type==="turn_done"){remaining=data.remaining;phase="idle";text(remaining?"Response received. Wait for playback before next turn.":"Final response received.");}
          else if(data.type==="cancel_requested"){text("Provider cancellation requested; session ending.");}
          else if(data.type==="cancel_result"){text(data.confirmed?"Provider confirmed cancellation.":"Cancellation not confirmed; session ended.");}
          else if(data.type==="ended"){const message=phase==="stopping"?state.textContent:"Session ended. Review playback and provider charges.";finish(message,phase==="stopping");}
          else if(data.type==="error"){finish(data.message);}
          sync();
        }catch(_){finish("Invalid audio or control response.");}
      };
      ws.onerror=()=>finish("Connection unavailable; no automatic retry.");
      ws.onclose=()=>{if(!ended)finish("Session closed. Check provider charges before retrying.");};
      text("Connecting to isolated test runtime…");
    }catch(_){finish("Audio runtime unavailable.");}
  });
  speak.addEventListener("click",async()=>{
    if(speak.disabled)return;
    phase="permission";sync();
    try{
      const captured=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,echoCancellation:true,noiseSuppression:true},video:false});
      if(ended||phase!=="permission"){captured.getTracks().forEach(t=>t.stop());return;}
      stream=captured;source=ctx.createMediaStreamSource(stream);
      // ScriptProcessor is used for the isolated prototype; no silent fallback to wrong sample rate.
      processor=ctx.createScriptProcessor(2048,1,1);muted=ctx.createGain();muted.gain.value=0;
      source.connect(processor);processor.connect(muted);muted.connect(ctx.destination);
      sent=0;control("start");phase="recording";text("Speaking — up to eight seconds.");
      processor.onaudioprocess=e=>{
        if(phase!=="recording")return;
        const samples=e.inputBuffer.getChannelData(0),count=Math.min(samples.length,(MAX-sent)/2);
        if(count<=0){commit();return;}
        const buffer=new ArrayBuffer(count*2),view=new DataView(buffer);let energy=0;
        for(let i=0;i<count;i++){const x=Math.max(-1,Math.min(1,samples[i]));view.setInt16(i*2,x<0?x*32768:x*32767,true);energy+=x*x;}
        if(ws?.readyState!==WebSocket.OPEN||ws.bufferedAmount>65536){finish("Audio transport unavailable.");return;}
        ws.send(buffer);sent+=buffer.byteLength;id("level").value=Math.min(1,Math.sqrt(energy/count)*4);sync();
        if(sent>=MAX)commit();
      };
      timer=setTimeout(commit,8000);sync();
    }catch(_){finish("Microphone permission or capture failed.");}
  });
  send.addEventListener("click",commit);
  stop.addEventListener("click",()=>{if(phase==="closed")return;releaseMic();clearOutput();phase="stopping";sync();try{control("stop");text("Stopping session…");}catch(_){finish("Session stopped locally.");}});
  window.addEventListener("pagehide",()=>{finish("Closed.");if(ctx)ctx.close().catch(()=>{});});
})();
