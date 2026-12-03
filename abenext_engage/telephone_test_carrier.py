"""Fixed-origin carrier adapter for one locally authorized test. No retries."""
import asyncio
import base64
import json
import ssl
import urllib.request
from urllib.parse import urlencode
from abenext_engage.provider_test_policy import NoRedirect
from abenext_engage.twilio_setup_policy import validate
from abenext_engage.live_phone_policy import valid_number
from abenext_engage.live_call_ledger import CALL_SID,TERMINAL
from abenext_engage.telephone_paths import TEST
from abenext_engage.live_media_service import origin

class Carrier:
    def __init__(self,credentials,number,public_origin,seconds,*,direction="outgoing",opener=None):
        if direction not in ("incoming","outgoing"):raise ValueError("Exact direction required")
        self.direction=direction
        self.c=validate(credentials["sid"],credentials["token"],credentials["calling_number"])
        if not valid_number(number) or number==self.c["calling_number"] or type(seconds) is not int or not 30<=seconds<=60:
            raise ValueError("Exact bounded test recipient required")
        self.number=number
        self.origin=origin(public_origin)
        self.seconds=seconds
        self.url="https://api.twilio.com/2010-04-01/Accounts/"+self.c["sid"]+"/Calls"
        self.opener=opener or urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect(),urllib.request.HTTPSHandler(context=ssl.create_default_context()))
        self.submitted=False
    def request(self,suffix,form=None):
        headers={"Authorization":"Basic "+base64.b64encode((self.c["sid"]+":"+self.c["token"]).encode("ascii")).decode("ascii"),"Accept":"application/json","Accept-Encoding":"identity"}
        data=None
        if form is not None:
            data=urlencode(form).encode("ascii")
            headers["Content-Type"]="application/x-www-form-urlencoded"
        req=urllib.request.Request(self.url+suffix,data=data,headers=headers,method="POST" if data is not None else "GET")
        with self.opener.open(req,timeout=8) as response:
            raw=response.read(65537)
            if response.status not in (200,201) or len(raw)>65536:raise ValueError("Unconfirmed carrier response")
            return json.loads(raw)
    def identity(self,row,sid=None):
        if (not isinstance(row,dict) or not CALL_SID.fullmatch(str(row.get("sid","")))
                or (sid is not None and row["sid"]!=sid) or row.get("account_sid")!=self.c["sid"]
                or row.get("from")!=(self.c["calling_number"] if self.direction=="outgoing" else self.number)
                or row.get("to")!=(self.number if self.direction=="outgoing" else self.c["calling_number"])
                or row.get("direction")!=("outbound-api" if self.direction=="outgoing" else "inbound")):
            raise ValueError("Carrier identity unconfirmed")
        return row
    async def create(self,**kw):
        expected={"to":self.number,"from_":self.c["calling_number"],"timeout":20,"time_limit":self.seconds,
            "record":False,"status_callback":self.origin+TEST.status,"status_callback_method":"POST","status_callback_event":["completed"]}
        if self.direction!="outgoing" or self.submitted or set(kw)!=set(expected)|{"twiml"} or any(kw[k]!=v for k,v in expected.items()):
            raise PermissionError("Unexpected or duplicate call request")
        from xml.etree.ElementTree import fromstring
        xml=fromstring(kw["twiml"])
        gather=xml.find("Gather")
        if xml.tag!="Response" or gather is None or gather.get("action")!=self.origin+TEST.consent or xml.find("Hangup") is None or any(x.tag not in ("Response","Gather","Say","Hangup") for x in xml.iter()):
            raise PermissionError("Only approved test consent TwiML accepted")
        self.submitted=True
        form={"To":self.number,"From":self.c["calling_number"],"Twiml":kw["twiml"],"Timeout":20,"TimeLimit":self.seconds,"Record":"false",
            "StatusCallback":self.origin+TEST.status,"StatusCallbackMethod":"POST","StatusCallbackEvent":"completed"}
        row=await asyncio.to_thread(self.request,".json",form)
        return self.identity(row)["sid"]
    def inbound_route(self):
        url="https://api.twilio.com/2010-04-01/Accounts/"+self.c["sid"]+"/IncomingPhoneNumbers.json?"+urlencode({"PhoneNumber":self.c["calling_number"],"PageSize":20})
        headers={"Authorization":"Basic "+base64.b64encode((self.c["sid"]+":"+self.c["token"]).encode("ascii")).decode("ascii"),"Accept":"application/json","Accept-Encoding":"identity"}
        with self.opener.open(urllib.request.Request(url,headers=headers),timeout=8) as response:
            raw=response.read(262145)
            if response.status!=200 or len(raw)>262144:raise ValueError("Number routing unconfirmed")
        rows=json.loads(raw)["incoming_phone_numbers"]
        matches=[r for r in rows if r.get("account_sid")==self.c["sid"] and r.get("phone_number")==self.c["calling_number"]]
        if len(matches)!=1:raise ValueError("Exact test number required")
        r=matches[0]
        return r.get("voice_url")==self.origin+TEST.incoming and r.get("voice_method")=="POST" and not r.get("voice_application_sid") and not r.get("trunk_sid")
    async def fetch(self,sid):
        if not isinstance(sid,str) or not CALL_SID.fullmatch(sid):raise ValueError("Exact call SID required")
        return self.identity(await asyncio.to_thread(self.request,"/"+sid+".json"),sid)
    async def hangup(self,sid):
        row=await self.fetch(sid)
        status=row.get("status")
        if status in TERMINAL:return row
        if status not in ("queued","ringing","initiated","in-progress"):raise ValueError("Unknown carrier status")
        await asyncio.to_thread(self.request,"/"+sid+".json",{"Status":"completed" if status=="in-progress" else "canceled"})
        # A stop request is not evidence of termination; read exact identity again.
        return await self.fetch(sid)
