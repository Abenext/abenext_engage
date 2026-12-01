"""Historical read-only verification receipt, bound to current encrypted credentials."""
import hashlib
import json
from datetime import datetime, timezone
from abenext_engage.provider_credentials import read_cipher, store_cipher

def receipt_path(path):
    return path.with_name(path.stem+"-verification.enc")

def fingerprint(path,settings):
    return hashlib.sha256((read_cipher(path)+"\n"+json.dumps(settings,sort_keys=True,separators=(",",":"))).encode()).hexdigest()

def summary(path,settings,label):
    try:
        from frappe.utils.password import decrypt
        data=json.loads(decrypt(read_cipher(receipt_path(path))))
        if data["fingerprint"]!=fingerprint(path,settings) or data["verified"] is not True:
            return {"verified":False}
        timestamp=datetime.strptime(data["at"],"%Y-%m-%d %H:%M:%S").strftime("%Y-%m-%d %H:%M:%S")
        return {"verified":True,"verified_at":timestamp,"state":label+" verified (last check; live runtime not tested)"}
    except Exception:
        return {"verified":False}

def record(path,settings,result):
    from frappe.utils.password import encrypt
    try:
        payload={"fingerprint":fingerprint(path,settings),"verified":result.get("verified") is True,
                 "at":datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")}
        store_cipher(receipt_path(path),encrypt(json.dumps(payload,separators=(",",":"))))
    except Exception:
        return {**result,"reason":result.get("reason","")+"; historical verification status could not be stored"}
    return result
