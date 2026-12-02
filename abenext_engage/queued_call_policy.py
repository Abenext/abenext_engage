"""Pure queued authorization verification under the durable attempt lock."""
import hashlib
import hmac
import json
import math
import time

def fingerprint(config):
    return hashlib.sha256(json.dumps(config,sort_keys=True,separators=(",",":")).encode()).hexdigest()

def verify_authorization(config,digest,expires,now=None):
    now=time.time() if now is None else now
    if type(expires) not in (int,float) or not math.isfinite(expires) or not now<expires<=now+60:
        raise ValueError("Queued authorization expired")
    if not isinstance(digest,str) or not hmac.compare_digest(fingerprint(config),digest):
        raise ValueError("Authorized route changed")
    return True
