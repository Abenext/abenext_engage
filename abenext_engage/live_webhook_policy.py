"""Pure signed inbound request validation, not an HTTP route.

The caller supplies an operator-owned fixed public origin and the Twilio SDK
validator initialized with the saved auth token. Never use Host or forwarded
headers to build a signing URL. Durable reservation is a separate mandatory gate.
"""
import re
from urllib.parse import urlsplit
from abenext_engage.inbound_policy import decode_form
from abenext_engage.live_phone_policy import validate,permits

PATH="/engage-live/incoming"

def signed_inbound(raw,signature,origin,account_sid,calling_number,settings,validator,*,path=PATH):
    from abenext_engage.telephone_paths import LIVE,TEST
    if path not in (LIVE.incoming,TEST.incoming):raise ValueError("Fixed inbound path required")
    config=validate(settings)
    u=urlsplit(origin)
    if (u.scheme!="https" or not u.hostname or u.username or u.password or
            u.port not in (None,443) or u.path or u.query or u.fragment):
        raise ValueError("Fixed HTTPS origin required")
    if not isinstance(signature,str) or not 1<=len(signature)<=128:
        raise ValueError("Signature required")
    form=decode_form(raw)
    if not validator.validate(origin+path,form,signature):
        raise ValueError("Signature invalid")
    sid=form.get("CallSid","")
    if (not re.fullmatch(r"CA[0-9a-fA-F]{32}",sid)
            or not re.fullmatch(r"AC[0-9a-fA-F]{32}",account_sid)
            or form.get("AccountSid")!=account_sid or form.get("Direction")!="inbound"
            or form.get("To")!=calling_number or not config["incoming"]
            or not permits(config,"incoming",form.get("From"))):
        raise ValueError("Inbound route not authorized")
    return {"request":"in:"+sid,"sid":sid,"number":form["From"]}
