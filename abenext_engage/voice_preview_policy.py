"""Bounded scripted Realtime test. No customer audio or arbitrary prompts."""
import base64
import io
import wave
from abenext_engage.ai_policy import validate_settings

CONFIRM = "AUTHORIZED_SYNTHETIC_AUDIO_TEST"
MAX_PCM = 48000 * 15
PROMPTS = {
    "English": ("Say: My fictional test code is blue seven. Remember it for the next question.",
                "What was the fictional test code? Answer briefly."),
    "Urdu": ("اردو میں کہیں: میرا فرضی ٹیسٹ کوڈ نیلا سات ہے۔ اسے یاد رکھیں۔",
             "فرضی ٹیسٹ کوڈ کیا تھا؟ مختصر جواب اردو میں دیں۔"),
}
FORMAT = {"type":"audio/pcm","rate":24000}


def validate_language(language):
    if not isinstance(language,str) or language not in PROMPTS:
        raise ValueError("Select English or Urdu")
    return language


def session_event(settings):
    settings=validate_settings(settings)
    return {"type":"session.update","session":{"type":"realtime",
        "instructions":"This is a fictional internal voice test. Answer only the test question in one short sentence. No tools or personal information.",
        "output_modalities":["audio"],"max_output_tokens":128,"tools":[],
        "audio":{"input":{"format":FORMAT.copy(),"turn_detection":None},
                 "output":{"format":FORMAT.copy(),"voice":settings["voice"]}}}}


def confirmed(event,settings):
    if not isinstance(event,dict) or event.get("type")!="session.updated":
        return False
    try:
        session=event["session"]
        audio=session["audio"]
        return (session["type"]=="realtime" and session["model"]==settings["realtime_model"]
                and audio["input"]["format"]==FORMAT and audio["input"]["turn_detection"] is None
                and audio["output"]["format"]==FORMAT and audio["output"]["voice"]==settings["voice"])
    except (KeyError,TypeError):
        return False


def wav_base64(pcm):
    if not isinstance(pcm,bytes) or not pcm or len(pcm)%2 or len(pcm)>MAX_PCM:
        raise ValueError("Invalid or oversized output audio")
    stream=io.BytesIO()
    with wave.open(stream,"wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(24000)
        out.writeframes(pcm)
    return base64.b64encode(stream.getvalue()).decode("ascii")


def check_output(value):
    """Validate subprocess output before returning audio to the browser."""
    if not isinstance(value,dict) or value.get("verified") is not True:
        raise ValueError("Preview unavailable")
    turns=value.get("turns")
    if not isinstance(turns,list) or len(turns)!=2:
        raise ValueError("Incomplete preview")
    result=[]
    for item in turns:
        if not isinstance(item,str) or len(item)>((MAX_PCM+44+2)//3)*4:
            raise ValueError("Invalid audio result")
        raw=base64.b64decode(item,validate=True)
        with wave.open(io.BytesIO(raw),"rb") as audio:
            if (audio.getnchannels()!=1 or audio.getsampwidth()!=2 or audio.getframerate()!=24000
                    or not 0<audio.getnframes()*2<=MAX_PCM or len(audio.readframes(audio.getnframes()))!=audio.getnframes()*2):
                raise ValueError("Invalid audio format")
        result.append(item)
    return result
