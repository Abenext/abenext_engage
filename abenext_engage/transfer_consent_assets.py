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


def load_private_wav(private,name,approved_sha256):
    """Read a provisioned operator-owned WAV without following symlinks.

    Exact content digest is mandatory. No arbitrary paths, URL fetch, generated
    voice, or implicit approval. Existing frame validator verifies format.
    """
    import os
    import stat
    import re
    from pathlib import Path
    if not isinstance(name,str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}\.wav",name):
        raise ValueError("Simple approved WAV filename required")
    root=Path(private)/"engage-transfer-audio"
    if root.is_symlink() or not root.is_dir():raise ValueError("Private audio directory required")
    flags=os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK
    directory=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        info=os.fstat(directory)
        if info.st_uid!=os.getuid() or info.st_mode&0o077:raise ValueError("Private audio directory permissions")
        fd=os.open(name,flags,dir_fd=directory)
        with os.fdopen(fd,"rb") as stream:
            info=os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode&0o077:
                raise ValueError("Private audio file permissions")
            raw=stream.read(330001)
        wav_frames(raw,approved_sha256)
        return raw
    finally:
        os.close(directory)
