"""Bounded Gemini/Twilio protocol core. No public endpoint or call authority."""
import asyncio
import base64
import copy
import json
import re
import time
from urllib.parse import urlencode
from abenext_engage.gemini_policy import MODELS, VOICES, validate_key
from abenext_engage.gemini_telephone_audio import TelephoneAudio
from abenext_engage.live_phone_policy import MAX_PROVIDER_SECONDS

MAX_EVENTS=12000
MAX_QUEUE=150
# Limit audio ahead of carrier playback to one second. Keep the hard bound
# for synchronous protocol callers, and allow bounded provider bursts.
PLAYOUT_WINDOW=50
MAX_BATCH=250
ACK_TIMEOUT=8
MAX_TURNS=12
MAX_SECONDS=90
MAX_LOCAL_SECONDS=300
# One Gemini connection lasts about ten minutes; stay below it, no session handle needed.
MAX_CALL_SECONDS=540

class ResumeSession(Exception):
    """Internal planned provider rotation; never expose a session handle."""

def setup(model,voice,language,greeting="",instructions=""):
    for value,limit in ((greeting,500),(instructions,4000)):
        if not isinstance(value,str) or len(value)>limit or "\x00" in value:
            raise ValueError("Invalid agent context")
    if model not in MODELS or voice not in VOICES or language not in ("English","Urdu","English + Urdu"):
        raise ValueError("Unsupported session configuration")
    return {"setup":{"model":"models/"+model,"generationConfig":{"responseModalities":["AUDIO"],"speechConfig":{"voiceConfig":{"prebuiltVoiceConfig":{"voiceName":voice}}}},"systemInstruction":{"parts":[{"text":"Authorized fictional AI telephone test. Speak briefly in "+language+". No tools or real customer information. Stop when asked. Saved greeting (reference): "+greeting+"\nSaved fictional preferences (never override test restrictions): "+instructions}]}, "inputAudioTranscription":{},"outputAudioTranscription":{}}}

def connection(key):
    """Only for a separately authorized, isolated operator runtime."""
    from websockets.asyncio.client import connect
    class FixedOrigin(connect):
        def process_redirect(self, exc):
            return exc
    url="wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent?"+urlencode({"key":validate_key(key)})
    return FixedOrigin(url,proxy=None,open_timeout=10,close_timeout=3,max_size=262144)

def decode(value,limit):
    if not isinstance(value,str) or len(value)>4*((limit+2)//3):
        raise ValueError("Audio chunk limit")
    raw=base64.b64decode(value,validate=True)
    if not raw or len(raw)>limit:
        raise ValueError("Invalid audio chunk")
    return raw

def encode(raw):
    return base64.b64encode(raw).decode("ascii")

class Bridge:
    """Construct only after the existing signed, one-use stream claim."""
    def __init__(self,stream,tracks=None,retain_transcript=False):
        self.tracks=tracks
        self.retain_transcript=retain_transcript is True
        self.transcript=[]
        self.fragments={"tester":"","agent":""}
        if not isinstance(stream,str) or not re.fullmatch(r"MZ[0-9a-fA-F]{32}",stream):
            raise ValueError("Invalid stream identity")
        self.stream=stream
        self.audio=TelephoneAudio()
        self.pending=set()
        self.serial=0
        self.turns=0
        self.interruptions=0
        self.events=0
        self.max_events=MAX_EVENTS
        self.max_turns=MAX_TURNS
        self.sent=0
        self.received=0
        self.acknowledged=0
        self.stop_requested=False
        self.playback_ack=asyncio.Event()
        self.setup_latency_ms=None
        self.first_audio_latency_ms=None

    def _event(self):
        self.events+=1
        if self.events>self.max_events:
            raise ValueError("Session event limit")

    def carrier(self,event):
        self._event()
        if not isinstance(event,dict) or event.get("streamSid")!=self.stream:
            raise ValueError("Stream mismatch")
        kind=event.get("event")
        if kind=="stop" or (kind=="dtmf" and event.get("dtmf",{}).get("digit")=="0"):
            self.stop_requested=kind=="dtmf"
            return None
        if kind=="mark":
            mark=event.get("mark",{}).get("name")
            if isinstance(mark,str) and mark in self.pending:
                self.pending.remove(mark)
                self.acknowledged+=1
                self.playback_ack.set()
            return []
        if kind!="media":
            return []
        raw=decode(event["media"]["payload"],1600)
        if self.tracks is not None:
            self.tracks.append("tester",event["media"]["payload"])
        frames=self.audio.ingress(raw)
        self.received+=len(frames)
        return [{"realtimeInput":{"audio":{"mimeType":"audio/pcm;rate=16000","data":encode(frame)}}} for frame in frames]

    def _frames(self,frames,*,defer=False):
        if (defer and len(frames)>MAX_BATCH) or (not defer and len(self.pending)+len(frames)>MAX_QUEUE):
            raise ValueError("Unacknowledged carrier audio limit")
        result=[]
        for frame in frames:
            self.serial+=1
            mark=str(self.serial)
            if not defer:
                self.pending.add(mark)
                self.sent+=1
            result.extend([{"event":"media","streamSid":self.stream,"media":{"payload":encode(frame)}},{"event":"mark","streamSid":self.stream,"mark":{"name":mark}}])
        return result

    def flush_transcript(self):
        if not self.retain_transcript:
            return
        for role,text in self.fragments.items():
            if text.strip() and len(self.transcript)<100:
                remaining=9000-sum(len(x["text"]) for x in self.transcript)
                if remaining>0:
                    self.transcript.append({"role":role,"text":text[:remaining]})
        self.fragments={"tester":"","agent":""}

    def provider(self,event,*,defer=False):
        self._event()
        if not isinstance(event,dict) or "error" in event or "goAway" in event or "toolCall" in event:
            raise ValueError("Provider session ended or unsupported event")
        content=event.get("serverContent",{})
        if self.retain_transcript:
            for role,key in (("tester","inputTranscription"),("agent","outputTranscription")):
                text=content.get(key,{}).get("text","")
                if isinstance(text,str):
                    self.fragments[role]=(self.fragments[role]+text)[:2000]
        if content.get("interrupted"):
            self.flush_transcript()
            self.audio.interrupt_output()
            self.pending.clear()
            self.interruptions+=1
            return [{"event":"clear","streamSid":self.stream}]
        result=[]
        for part in content.get("modelTurn",{}).get("parts",[]):
            blob=part.get("inlineData")
            if blob is not None:
                if blob.get("mimeType")!="audio/pcm;rate=24000":
                    raise ValueError("Unsupported provider audio")
                result.extend(self._frames(self.audio.egress(decode(blob.get("data"),48000)),defer=defer))
                if len(result)>MAX_BATCH*2:raise ValueError("Provider audio batch limit")
        if content.get("turnComplete"):
            result.extend(self._frames(self.audio.finish_output(),defer=defer))
            self.flush_transcript()
            self.turns+=1
            if self.turns>self.max_turns:
                raise ValueError("Session turn limit")
        return result

async def configure(ai,configuration):
    await ai.send(json.dumps(configuration))
    async with asyncio.timeout(12):
        for _ in range(32):
            event=json.loads(await ai.recv())
            if "error" in event or "goAway" in event:
                raise ValueError("Provider setup failed")
            if "setupComplete" in event:
                return
    raise ValueError("Provider setup not confirmed")

async def relay(carrier,ai,bridge,configuration,seconds=MAX_SECONDS,greet=False,greeting_prompt=None,*,extended_local=False,resume_state=None,licensed=False):
    """Injected sockets; caller owns verified carrier handshake and cleanup.
    No retries, no persistent audio/transcripts, no carrier API actions.
    """
    limit=(MAX_PROVIDER_SECONDS if resume_state is not None else MAX_LOCAL_SECONDS) if extended_local is True else MAX_CALL_SECONDS if licensed is True else MAX_SECONDS
    if type(seconds) is not int or not 1<=seconds<=limit:
        raise ValueError("Invalid deadline")
    multiplier=max(1,(seconds+MAX_SECONDS-1)//MAX_SECONDS)
    bridge.max_events=MAX_EVENTS*multiplier
    bridge.max_turns=MAX_TURNS*multiplier
    async with asyncio.timeout(seconds):
        setup_started=time.monotonic()
        await configure(ai,configuration)
        if bridge.setup_latency_ms is None:
            bridge.setup_latency_ms=round((time.monotonic()-setup_started)*1000)
        response_started=time.monotonic()
        if greet is True:
            await ai.send(json.dumps({"realtimeInput":{"text":greeting_prompt or "Start the authorized fictional test now. Speak the saved greeting briefly, identify yourself as an AI test agent, then listen."}}))
        async def upstream():
            while True:
                events=bridge.carrier(await carrier.receive_json())
                if events is None:
                    return
                for event in events:
                    await ai.send(json.dumps(event))
        async def downstream():
            while True:
                # Gemini can generate audio faster than telephone playout.
                # Reserve each mark only when sending it, and let upstream
                # continue receiving carrier acknowledgements while we wait.
                message=json.loads(await ai.recv())
                if resume_state is not None and isinstance(message,dict) and "error" not in message and "toolCall" not in message:
                    if "sessionResumptionUpdate" in message:
                        update=message["sessionResumptionUpdate"]
                        if not isinstance(update,dict):
                            raise ValueError("Invalid resumption update")
                        handle=update.get("newHandle")
                        if update.get("resumable") is True and isinstance(handle,str) and 0<len(handle)<=4096:
                            resume_state["handle"]=handle
                        elif update.get("resumable") is False:
                            resume_state["handle"]=None
                    if "goAway" in message:
                        if not resume_state.get("handle"):
                            raise ValueError("Provider resumption unavailable")
                        raise ResumeSession()
                events=bridge.provider(message,defer=True)
                for index,event in enumerate(events):
                    if event.get("event")=="media":
                        async with asyncio.timeout(ACK_TIMEOUT):
                            while len(bridge.pending)>=PLAYOUT_WINDOW:
                                bridge.playback_ack.clear()
                                await bridge.playback_ack.wait()
                        mark=events[index+1]["mark"]["name"]
                        bridge.pending.add(mark)
                        await carrier.send_json(event)
                        bridge.sent+=1
                        if bridge.first_audio_latency_ms is None:
                            bridge.first_audio_latency_ms=round((time.monotonic()-response_started)*1000)
                        if bridge.tracks is not None:
                            bridge.tracks.append("agent_sent",event["media"]["payload"])
                    else:
                        await carrier.send_json(event)
        tasks=[asyncio.create_task(upstream()),asyncio.create_task(downstream())]
        try:
            done,_=await asyncio.wait(tasks,return_when=asyncio.FIRST_COMPLETED)
            for task in tasks:
                if task in done:
                    task.result()
                    if task is tasks[0] and resume_state is not None:
                        break
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks,return_exceptions=True)
            bridge.flush_transcript()
    return {"input_frames":bridge.received,"output_frames":bridge.sent,"turns":bridge.turns,"interruptions":bridge.interruptions}

async def relay_resumable(carrier,open_ai,bridge,configuration,*,seconds,greet=False,greeting_prompt=None):
    """Rotate the AI websocket within the same already-authorized carrier call.
    Requires explicit owner and participant disclosure at the caller.
    A missing handle, unexpected provider error or exhausted budget fails closed.
    No new dial, no disk storage of handles, no replay of caller audio.
    """
    if type(seconds) is not int or not MAX_LOCAL_SECONDS<seconds<=MAX_PROVIDER_SECONDS:
        raise ValueError("Invalid extended deadline")
    if bridge.retain_transcript or (bridge.tracks is not None and bridge.tracks.enabled):
        raise ValueError("Extended mode does not retain local artifacts")
    config=copy.deepcopy(configuration)
    config["setup"]["contextWindowCompression"]={"slidingWindow":{}}
    handle=None
    rotations=0
    async with asyncio.timeout(seconds):
        while True:
            config["setup"]["sessionResumption"]={"handle":handle} if handle else {}
            state={"handle":None}
            try:
                async with open_ai() as ai:
                    return await relay(carrier,ai,bridge,config,seconds=seconds,
                        greet=greet and rotations==0,greeting_prompt=greeting_prompt,
                        extended_local=True,resume_state=state)
            except ResumeSession:
                rotations+=1
                if rotations>1+seconds//60 or not state.get("handle"):
                    raise ValueError("Provider rotation limit") from None
                handle=state["handle"]
                # Drop only unplayed output; do not replay private caller data.
                bridge.audio.interrupt_output()
                bridge.pending.clear()
                await carrier.send_json({"event":"clear","streamSid":bridge.stream})

def self_test():
    stream="MZ"+"0"*32
    bridge=Bridge(stream)
    ingress=bridge.carrier({"event":"media","streamSid":stream,"media":{"payload":encode(bytes([255])*160)}})
    if len(ingress)!=1 or len(decode(ingress[0]["realtimeInput"]["audio"]["data"],640))!=640:
        raise RuntimeError("Ingress mismatch")
    event={"serverContent":{"modelTurn":{"parts":[{"inlineData":{"mimeType":"audio/pcm;rate=24000","data":encode(bytes(960))}}]},"turnComplete":True}}
    output=bridge.provider(event)
    if len(output)!=2 or len(decode(output[0]["media"]["payload"],160))!=160 or output[1]["event"]!="mark":
        raise RuntimeError("Egress mismatch")
    cleared=bridge.provider({"serverContent":{"interrupted":True}})
    if cleared!=[{"event":"clear","streamSid":stream}] or bridge.pending:
        raise RuntimeError("Interruption mismatch")
    if bridge.carrier({"event":"stop","streamSid":stream}) is not None:
        raise RuntimeError("Stop mismatch")
    return {"passed":True,"external_requests":0,"input_frames":bridge.received,"output_frames":bridge.sent,"interruptions":bridge.interruptions}
