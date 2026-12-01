"""Read-only Twilio number capability; no purchase, update, dial or webhook changes."""
import base64
import json
import ssl
import urllib.request
import urllib.error
from urllib.parse import urlencode
from abenext_engage.twilio_setup_policy import validate
from abenext_engage.provider_test_policy import NoRedirect

def number_read(sid,token,number,opener=None):
    data=validate(sid,token,number)
    if opener is None:
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect(),urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    url="https://api.twilio.com/2010-04-01/Accounts/"+data["sid"]+"/IncomingPhoneNumbers.json?"+urlencode({"PhoneNumber":number,"PageSize":20})
    request=urllib.request.Request(url,headers={"Authorization":"Basic "+base64.b64encode((sid+":"+token).encode("ascii")).decode("ascii"),"Accept":"application/json","Accept-Encoding":"identity"},method="GET")
    def result(ok,reason):return {"verified":ok,"reason":reason}
    try:
        with opener.open(request,timeout=10) as response:
            raw=response.read(262145)
            if response.status!=200 or len(raw)>262144:return result(False,"Number metadata unavailable")
            payload=json.loads(raw)
            rows=payload.get("incoming_phone_numbers")
            if not isinstance(rows,list):return result(False,"Number metadata not confirmed")
            matches=[r for r in rows if isinstance(r,dict) and r.get("account_sid")==sid and r.get("phone_number")==number]
            if len(matches)!=1:return result(False,"Configured number not confirmed among returned account numbers")
            caps=matches[0].get("capabilities")
            if not isinstance(caps,dict) or caps.get("voice",caps.get("Voice")) is not True:return result(False,"Voice capability not confirmed")
            return result(True,"Configured number voice capability verified; no call or routing tested")
    except urllib.error.HTTPError as exc:
        exc.close()
        return result(False,"Number metadata request rejected")
    except (OSError,ValueError,TypeError,AttributeError):
        return result(False,"Number metadata unavailable")
