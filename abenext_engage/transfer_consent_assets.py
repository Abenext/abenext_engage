"""Approved audio bundle preparation for isolated integration.

No TTS request, speech recognizer, public audio endpoint or caller consent
is created here. Caller must separately authenticate playback and response.
"""
import hashlib
import hmac
import json
from abenext_engage.live_phone_policy import validate
from abenext_engage.transfer_media import wav_frames
from abenext_engage.live_call_ledger import DIGEST

def urdu_text(settings,stage):
    s=validate(settings)
    if type(stage) is not int or stage not in (1,2):raise ValueError("Consent stage required")
    if stage==1:
        return "السلام علیکم۔ میں ایک خودکار اے آئی معاون ہوں۔ آپ کی آواز اے آئی سروس کے ذریعے استعمال ہوگی۔ اجازت ہے تو ایک دبائیں، ورنہ کال بند کریں۔"
    items=[]
    if s["recording"]:items.append("آواز کی ریکارڈنگ")
    if s["transcript"]:items.append("گفتگو کی تحریر")
    if s["automatic_summary"]:items.append("اے آئی خلاصہ")
    if not items:raise ValueError("No artifact consent requested")
    return "اس کال میں "+"، ".join(items)+" زیادہ سے زیادہ "+str(s["retention_days"])+" دن محفوظ رکھا جائے گا۔ الگ اجازت کے لیے ایک دبائیں، ورنہ کال بند کریں۔"

def approval_digest(settings,stage,audio):
    if not isinstance(audio,bytes):raise ValueError("Approved WAV required")
    text=urdu_text(settings,stage)
    return hashlib.sha256(json.dumps({"stage":stage,"text":text,"audio_sha256":hashlib.sha256(audio).hexdigest()},
        ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()

def consent_frames(settings,stage,audio,approved_digest):
    if (not isinstance(approved_digest,str) or not DIGEST.fullmatch(approved_digest)
            or not hmac.compare_digest(approval_digest(settings,stage,audio),approved_digest)):
        raise ValueError("Exact approved Urdu disclosure required")
    return wav_frames(audio,hashlib.sha256(audio).hexdigest())

def hold_frames(audio,approved_digest):
    """Existing bounded WAV validation; operator must own/licence the asset."""
    return wav_frames(audio,approved_digest)

def keypad_choice(stage,digits,*,playback_confirmed,stopped):
    """A conservative internal decision after independently verified playback."""
    if type(stage) is not int or stage not in (1,2):raise ValueError("Consent stage required")
    if playback_confirmed is not True or stopped is not False:return "unconfirmed"
    return "accepted" if digits=="1" else "declined"
