"""Single-use signed inbound E1 webhook, independent of Frappe and network."""
import re
from urllib.parse import parse_qsl

def decode_form(raw):
    if not isinstance(raw,bytes) or not 0<len(raw)<=16384:
        raise ValueError("Form size")
    pairs=parse_qsl(raw.decode("utf-8"),keep_blank_values=True,strict_parsing=True,max_num_fields=100,encoding="utf-8",errors="strict")
    result=dict(pairs)
    if len(result)!=len(pairs) or any(not k or len(k)>128 or len(v)>4096 for k,v in pairs):
        raise ValueError("Ambiguous form")
    return result

class InboundGate:
    """One claim per reserved attempt. Called only on the runtime event loop."""
    def __init__(self,config,validator):
        self.config=config
        self.validator=validator
        self.claimed=False
    def claim(self,form,signature):
        if self.claimed or self.config.get("inbound_authorized") is not True or not signature or not isinstance(form,dict):
            return None
        try:
            if not self.validator.validate(self.config["public_base"]+"/engage-e1/incoming",form,signature):
                return None
            sid=form.get("CallSid","")
            if not re.fullmatch(r"CA[0-9a-fA-F]{32}",sid):
                return None
            if (form.get("AccountSid")!=self.config["account_sid"]
                or form.get("Direction")!="inbound"
                or form.get("From")!=self.config["to_number"]
                or form.get("To")!=self.config["from_number"]):
                return None
        except Exception:
            return None
        self.claimed=True
        return sid
