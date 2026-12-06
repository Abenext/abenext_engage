"""Exact announcement quality-review receipt, never a live route approval."""
import hashlib,json
from abenext_engage.announcement_manager_policy import validate,ROLES
from abenext_engage.announcement_custom_wav import identity,inspect
from abenext_engage.announcement_draft_storage import read_cipher,store_cipher

def record(agent,revision,role,settings,raw):
    identity(agent,revision,role)
    s=validate(settings)
    meta=inspect(raw)
    body={"agent":agent,"revision":revision,"role":role,"locale":s["locale"],
          "provider":s["provider"],"voice":s["voice"],"text":s["scripts"][role],
          "sha256":meta["sha256"],"reviewer":"Administrator"}
    digest=hashlib.sha256(json.dumps(body,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    return {"review_digest":digest,"sha256":meta["sha256"],"quality_reviewed":True,"live_enabled":False}

def path(private,agent,revision,role):
    identity(agent,revision,role)
    return private/("engage-announcement-receipt-"+agent+"-"+role+".enc")

def save(private,agent,revision,role,settings,raw,expected_hash,encrypt,decrypt):
    r=record(agent,revision,role,settings,raw)
    if r["sha256"]!=expected_hash:raise ValueError("Reviewed audio changed")
    p=path(private,agent,revision,role)
    store_cipher(p,encrypt(json.dumps(r,separators=(",",":"))))
    if json.loads(decrypt(read_cipher(p)))!=r:raise ValueError("Receipt read-back failed")
    return r

def status(private,agent,revision,role,settings,raw,decrypt):
    r=record(agent,revision,role,settings,raw)
    try:old=json.loads(decrypt(read_cipher(path(private,agent,revision,role))))
    except FileNotFoundError:return False
    return old==r
