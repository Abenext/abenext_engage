"""One-time public, non-personal Urdu consent audio for the local owner route."""
import base64
import hashlib
import io
import json
import os
import re
import stat
import tempfile
import urllib.request
import wave
from pathlib import Path

TEXT="السلام علیکم! خوش آمدید۔ میں آپ کا اے آئی معاون ہوں۔ اس گفتگو کے لیے آپ کی آواز ہمارے اے آئی فراہم کنندہ کو بھیجی جائے گی۔ اگر آپ اس پر رضامند ہیں تو براہِ کرم اپنے فون پر ایک دبائیں۔ اگر آپ رضامند نہیں ہیں تو کوئی بٹن نہ دبائیں۔ شکریہ۔"
EXTENDED_TEXT=TEXT.replace("اگر آپ اس پر رضامند ہیں", "طویل گفتگو جاری رکھنے کے لیے اے آئی فراہم کنندہ گفتگو کی حالت، بشمول آواز، چوبیس گھنٹے تک محفوظ کر سکتا ہے۔ اگر آپ اس پر رضامند ہیں")
MODEL="gemini-3.8-flash-tts"
MAX=2_000_000
NAME=re.compile(r"engage-urdu-consent-[0-9a-f]{64}\.wav")

def validate_audio(raw):
    if not isinstance(raw,bytes) or not 44<len(raw)<=MAX:
        raise ValueError("Invalid consent audio size")
    with wave.open(io.BytesIO(raw),"rb") as w:
        if w.getnchannels()!=1 or w.getsampwidth()!=2 or w.getframerate() not in (8000,16000,24000) or w.getcomptype()!="NONE":
            raise ValueError("Mono 16-bit PCM WAV required")
        count=w.getnframes()
        if not 4<=count/w.getframerate()<=40 or len(w.readframes(count))!=count*2:
            raise ValueError("Invalid consent audio duration")
    return hashlib.sha256(raw).hexdigest()

def validate_name(name):
    if not isinstance(name,str) or not NAME.fullmatch(name):
        raise ValueError("Exact consent audio file required")
    return name

def url_for(site,name):
    from abenext_engage.live_runtime_policy import site_name
    return "https://"+site_name(site)+"/files/"+validate_name(name)

def checked_file(directory,name):
    validate_name(name)
    path=Path(directory)/name
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        st=os.fstat(f.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_uid!=os.getuid() or st.st_mode&0o022 or st.st_size>MAX:
            raise ValueError("Unsafe consent audio")
        raw=f.read(MAX+1)
    if name!="engage-urdu-consent-"+validate_audio(raw)+".wav":
        raise ValueError("Consent audio content changed")
    return name

def generate(confirmation=None):
    """CLI only: one explicitly approved provider request, no call or customer data."""
    import frappe
    from abenext_engage.agent_api import require_admin
    from abenext_engage.gemini_setup import load,gate
    from abenext_engage.gemini_policy import NoRedirect
    require_admin()
    from abenext_engage.live_local_authority import SITE
    site=str(frappe.local.site)
    if site!=SITE or confirmation not in ("GENERATE_PUBLIC_URDU_CONSENT_AUDIO","GENERATE_PUBLIC_URDU_EXTENDED_CONSENT_AUDIO"):
        raise PermissionError("Explicit local audio generation approval required")
    gate()
    script=EXTENDED_TEXT if confirmation=="GENERATE_PUBLIC_URDU_EXTENDED_CONSENT_AUDIO" else TEXT
    payload={"model":MODEL,"input":[{"type":"user_input","content":[{"type":"text","text":script,
        "annotations":[{"type":"speech_metadata","style":"Speak the exact Urdu script verbatim in a natural Pakistani accent, with warm, polite delivery, clear pronunciation, moderate pace and short pauses. Do not add words or commentary."}]}]}],
        "response_format":{"type":"audio"},"generation_config":{"speech_config":[{"voice":"Charon"}]}}
    req=urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/interactions",
        data=json.dumps(payload).encode(),headers={"x-goog-api-key":load(),"Content-Type":"application/json"},method="POST")
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect()).open(req,timeout=60) as response:
            raw=response.read(3_000_001)
            if response.status!=200 or len(raw)>3_000_000:raise ValueError("Unexpected audio response")
        result=json.loads(raw)
        blocks=[c for s in result.get("steps",[]) if s.get("type")=="model_output" for c in s.get("content",[]) if c.get("type")=="audio"]
        if len(blocks)!=1:raise ValueError("Expected one audio block")
        audio=base64.b64decode(blocks[0]["data"],validate=True)
        name="engage-urdu-consent-"+validate_audio(audio)+".wav"
    except Exception:
        raise RuntimeError("Gemini consent audio generation not confirmed; check model access/quota") from None
    directory=Path(frappe.get_site_path("public","files"))
    if not directory.is_dir() or directory.is_symlink():raise ValueError("Existing site public files directory required")
    fd,tmp=tempfile.mkstemp(prefix=".engage-consent-",dir=directory)
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(audio);f.flush();os.fsync(f.fileno());os.fchmod(f.fileno(),0o644)
        try:os.link(tmp,directory/name)
        except FileExistsError:pass
        checked_file(directory,name)
    finally:os.unlink(tmp)
    return {"file":name,"url":url_for(site,name),"review_required":True,"live_enabled":False}
