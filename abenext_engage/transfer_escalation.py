"""Bounded advisory escalation and caller-confirmed handover.

No arbitrary model tool call can dial. Whole-utterance heuristics only propose
an offer; an independently approved prompt and post-playback keypad choice
are required before a transfer. The runtime owns the authenticated stream.
"""
import asyncio
import hashlib
import hmac
import json
import unicodedata
from abenext_engage.transfer_media import play,wav_frames
from abenext_engage.live_call_ledger import Denied,DIGEST

REASONS=("unrecognized","no_answer","complex_query")
PROMPTS={
    "Urdu":"کیا آپ کسی انسانی نمائندے سے بات کرنا چاہتے ہیں؟ منتقلی کے لیے ایک دبائیں، گفتگو جاری رکھنے کے لیے دو دبائیں، یا کال ختم کرنے کے لیے صفر دبائیں۔",
    "English":"Would you like to speak with a human representative? Press one to transfer, two to continue with the AI, or zero to end the call.",
    "English + Urdu":"Would you like to speak with a human representative? Press one to transfer, two to continue with the AI, or zero to end the call. انسانی نمائندے سے بات کرنے کے لیے ایک، گفتگو جاری رکھنے کے لیے دو، یا کال ختم کرنے کے لیے صفر دبائیں۔",
}
PHRASES={
    "unrecognized":{"i did not understand your question","i could not understand you",
        "i did not understand what you said","معذرت میں آپ کی بات نہیں سمجھ سکا",
        "میں آپ کی بات نہیں سمجھ سکا","i didn't understand your question"},
    "no_answer":{"i do not know the answer","i cannot answer that question",
        "i don't have the answer","مجھے اس سوال کا جواب معلوم نہیں",
        "میں اس سوال کا جواب نہیں دے سکتا"},
    "complex_query":{"this is a complex question","this requires a specialist",
        "this is too complicated for me","یہ ایک پیچیدہ سوال ہے",
        "اس معاملے میں کسی ماہر کی ضرورت ہے"},
}

def normalize(value):
    if not isinstance(value,str) or not 1<=len(value)<=240:return ""
    return " ".join(unicodedata.normalize("NFKC",value).casefold().strip(" .!?؟۔،").split())

def advisory_reason(text):
    text=normalize(text)
    return next((reason for reason,phrases in PHRASES.items() if text in phrases),None)

def approval_digest(language,triggers,failed_attempts,audio):
    if language not in PROMPTS or not isinstance(audio,bytes):
        raise Denied("Approved escalation language and WAV required")
    if (not isinstance(triggers,list) or not triggers or any(r not in REASONS for r in triggers)
            or len(set(triggers))!=len(triggers) or type(failed_attempts) is not int
            or not 1<=failed_attempts<=3):
        raise Denied("Bounded escalation policy required")
    return hashlib.sha256(json.dumps({"language":language,"text":PROMPTS[language],
        "triggers":sorted(triggers),"failed_attempts":failed_attempts,
        "audio_sha256":hashlib.sha256(audio).hexdigest()},sort_keys=True,ensure_ascii=False,
        separators=(",",":")).encode()).hexdigest()

def validate_bundle(bundle,language):
    if not isinstance(bundle,dict) or set(bundle)!={"triggers","failed_attempts","audio","approval_digest"}:
        raise Denied("Exact approved escalation bundle required")
    digest=bundle["approval_digest"]
    if (not isinstance(digest,str) or not DIGEST.fullmatch(digest)
            or not hmac.compare_digest(approval_digest(language,bundle["triggers"],bundle["failed_attempts"],bundle["audio"]),digest)):
        raise Denied("Escalation approval changed")
    frames=wav_frames(bundle["audio"],hashlib.sha256(bundle["audio"]).hexdigest())
    return {"triggers":tuple(bundle["triggers"]),"failed_attempts":bundle["failed_attempts"],"frames":frames}

class Advisory:
    def __init__(self,triggers,failed_attempts):
        self.triggers=tuple(triggers)
        self.failed_attempts=failed_attempts
        self.count=0
    def turn(self,text):
        reason=advisory_reason(text)
        if reason not in self.triggers:
            self.count=0
            return None
        if reason=="unrecognized":
            self.count+=1
            return reason if self.count>=self.failed_attempts else None
        self.count=0
        return reason

async def confirm(ws,stream,frames,stop,deadline):
    if stop():return "stopped"
    if deadline-asyncio.get_running_loop().time()<len(frames)*.02+10:return "declined"
    await ws.send_json({"event":"clear","streamSid":stream})
    if await play(ws,stream,frames,stop,timeout=25) is not True or stop():return "stopped"
    async def receive():
        while not stop():
            event=await ws.receive_json()
            if not isinstance(event,dict) or event.get("streamSid")!=stream:return "stopped"
            if event.get("event") in ("stop","clear"):return "stopped"
            if event.get("event")=="dtmf":
                digit=event.get("dtmf",{}).get("digit")
                if digit in ("0","1","2"):
                    return {"0":"stopped","1":"accepted","2":"declined"}[digit]
        return "stopped"
    task=asyncio.create_task(receive())
    try:
        async with asyncio.timeout(min(8,max(.01,deadline-asyncio.get_running_loop().time()))):
            while not task.done():
                if stop():return "stopped"
                await asyncio.sleep(.05)
            return "stopped" if stop() else task.result()
    except TimeoutError:
        return "declined"
    finally:
        if not task.done():task.cancel()
        await asyncio.gather(task,return_exceptions=True)
