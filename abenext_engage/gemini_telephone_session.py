"""Bounded Gemini/Twilio protocol core. No public endpoint or call authority."""
import asyncio
import base64
import json
import re
import unicodedata
from urllib.parse import urlencode
from abenext_engage.gemini_policy import MODELS, VOICES, validate_key
from abenext_engage.gemini_telephone_audio import TelephoneAudio

MAX_EVENTS=12000
MAX_QUEUE=150
MAX_TURNS=12
MAX_SECONDS=90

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

def explicit_transfer_request(text):
    """Conservative whole-utterance match; never infer consent or a destination."""
    if not isinstance(text,str) or not 1<=len(text)<=160:return False
    text=unicodedata.normalize("NFKC",text).casefold()
    text=" ".join(text.strip(" .!?؟۔،").split())
    return text in {
        "connect me to a human","transfer me to a human","please transfer me to a representative",
        "i want to speak to a human","let me speak to a representative",
        "مجھے کسی نمائندے سے بات کرائیں","مجھے نمائندے سے بات کرنی ہے",
        "میری کال نمائندے کو منتقل کریں","مجھے کسی انسان سے بات کرنی ہے",
        "mujhe representative se baat karni hai","meri call representative ko transfer kar dein",
    }

class Bridge:
    """Construct only after the existing signed, one-use stream claim."""
    def __init__(self,stream,tracks=None,retain_transcript=False,transient_transfer=False):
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
        self.sent=0
        self.received=0
        self.acknowledged=0
        self.stop_requested=False
        self.transfer_requested=False
        self.transient_transfer=transient_transfer is True
        self.transfer_text=""
        self.transfer_text_invalid=False
        self.advisory=None
        self.advisory_text=""
        self.advisory_invalid=False
        self.suggested_reason=None
        self.transfer_reason="human_requested"
        self.carrier_ended=False
        self.language_monitor=None

    def _event(self):
        self.events+=1
        if self.events>MAX_EVENTS:
            raise ValueError("Session event limit")

    def carrier(self,event):
        self._event()
        if not isinstance(event,dict) or event.get("streamSid")!=self.stream:
            raise ValueError("Stream mismatch")
        kind=event.get("event")
        if kind=="stop" or (kind=="dtmf" and event.get("dtmf",{}).get("digit")=="0"):
            self.stop_requested=kind=="dtmf"
            self.carrier_ended=True
            self.transfer_requested=False
            self.suggested_reason=None
            return None
        if kind=="mark":
            mark=event.get("mark",{}).get("name")
            if isinstance(mark,str) and mark in self.pending:
                self.pending.remove(mark)
                self.acknowledged+=1
            return []
        if kind!="media":
            return []
        raw=decode(event["media"]["payload"],1600)
        if self.tracks is not None:
            self.tracks.append("tester",event["media"]["payload"])
        frames=self.audio.ingress(raw)
        self.received+=len(frames)
        return [{"realtimeInput":{"audio":{"mimeType":"audio/pcm;rate=16000","data":encode(frame)}}} for frame in frames]

    def _frames(self,frames):
        if len(self.pending)+len(frames)>MAX_QUEUE:
            raise ValueError("Unacknowledged carrier audio limit")
        result=[]
        for frame in frames:
            self.serial+=1
            mark=str(self.serial)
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

    def provider(self,event):
        self._event()
        if not isinstance(event,dict) or "error" in event or "goAway" in event or "toolCall" in event:
            raise ValueError("Provider session ended or unsupported event")
        content=event.get("serverContent",{})
        if self.transient_transfer:
            incoming=content.get("inputTranscription",{})
            if isinstance(incoming,dict) and "text" in incoming:
                fragment=incoming["text"]
                if not isinstance(fragment,str) or len(self.transfer_text)+len(fragment)>160:
                    self.transfer_text_invalid=True
                elif not self.transfer_text_invalid:
                    self.transfer_text+=fragment
            if content.get("interrupted"):
                self.transfer_text=""
                self.transfer_text_invalid=False
            elif content.get("turnComplete"):
                requested=not self.transfer_text_invalid and explicit_transfer_request(self.transfer_text)
                self.transfer_text=""
                self.transfer_text_invalid=False
                if requested:
                    self.transfer_requested=True
                    self.audio.interrupt_output()
                    self.pending.clear()
                    return [{"event":"clear","streamSid":self.stream}]
        if self.retain_transcript:
            for role,key in (("tester","inputTranscription"),("agent","outputTranscription")):
                text=content.get(key,{}).get("text","")
                if isinstance(text,str):
                    self.fragments[role]=(self.fragments[role]+text)[:2000]
        if self.advisory is not None:
            output=content.get("outputTranscription",{})
            if isinstance(output,dict) and "text" in output:
                fragment=output["text"]
                if not isinstance(fragment,str) or len(self.advisory_text)+len(fragment)>240:
                    self.advisory_invalid=True
                elif not self.advisory_invalid:self.advisory_text+=fragment
            if content.get("interrupted"):
                self.advisory_text=""
                self.advisory_invalid=False
                self.advisory.count=0
            elif content.get("turnComplete"):
                reason=self.advisory.turn("" if self.advisory_invalid else self.advisory_text)
                self.advisory_text=""
                self.advisory_invalid=False
                if reason and not self.carrier_ended:
                    self.suggested_reason=reason
                    self.flush_transcript()
                    self.audio.interrupt_output()
                    self.pending.clear()
                    return [{"event":"clear","streamSid":self.stream}]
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
                result.extend(self._frames(self.audio.egress(decode(blob.get("data"),48000))))
        if content.get("turnComplete"):
            result.extend(self._frames(self.audio.finish_output()))
            self.flush_transcript()
            self.turns+=1
            if self.turns>MAX_TURNS:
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

async def relay(carrier,ai,bridge,configuration,seconds=MAX_SECONDS,greet=False,greeting_prompt=None,transfer_digit=None):
    """Injected sockets; caller owns verified carrier handshake and cleanup.
    No retries, no persistent audio/transcripts, no carrier API actions.
    """
    if type(seconds) is not int or not 1<=seconds<=MAX_SECONDS:
        raise ValueError("Invalid deadline")
    async with asyncio.timeout(seconds):
        await configure(ai,configuration)
        if greet is True:
            await ai.send(json.dumps({"realtimeInput":{"text":greeting_prompt or "Start the authorized fictional test now. Speak the saved greeting briefly, identify yourself as an AI test agent, then listen."}}))
        async def upstream():
            while True:
                raw=await carrier.receive_json()
                if (transfer_digit=="9" and isinstance(raw,dict) and raw.get("streamSid")==bridge.stream
                        and raw.get("event")=="dtmf" and raw.get("dtmf",{}).get("digit")=="9"):
                    bridge.transfer_requested=True
                    return
                events=bridge.carrier(raw)
                if events is None:
                    return
                for event in events:
                    await ai.send(json.dumps(event))
        async def downstream():
            while True:
                provider_event=json.loads(await ai.recv())
                sample=None
                if bridge.language_monitor is not None:
                    from abenext_engage.live_language_review import turn_text
                    sample=turn_text(bridge,provider_event)
                for event in bridge.provider(provider_event):
                    await carrier.send_json(event)
                    if bridge.tracks is not None and event.get("event")=="media":
                        bridge.tracks.append("agent_sent",event["media"]["payload"])
                if bridge.transfer_requested or bridge.suggested_reason:return
                if sample is not None and bridge.language_monitor is not None:
                    # Observation after existing consent, never a second provider request.
                    # Disable on failure rather than blocking or retrying a live call.
                    try:
                        await asyncio.wait_for(asyncio.to_thread(bridge.language_monitor.observe,sample),0.5)
                    except Exception:
                        bridge.language_monitor=None
        tasks=[asyncio.create_task(upstream()),asyncio.create_task(downstream())]
        try:
            done,_=await asyncio.wait(tasks,return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks,return_exceptions=True)
            bridge.flush_transcript()
            bridge.transfer_text=""
            bridge.transfer_text_invalid=False
            bridge.advisory_text=""
            bridge.advisory_invalid=False
            if bridge.carrier_ended:
                bridge.transfer_requested=False
                bridge.suggested_reason=None
    return {"input_frames":bridge.received,"output_frames":bridge.sent,"turns":bridge.turns,"interruptions":bridge.interruptions}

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
