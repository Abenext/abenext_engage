"""Internal operator-owned call control service. No default authorization or startup."""
import asyncio
import re
from xml.etree.ElementTree import Element,SubElement,tostring
from abenext_engage.live_media_service import ConsentReceipt,prepare_media,origin
from abenext_engage.live_webhook_policy import signed_inbound
from abenext_engage.inbound_policy import decode_form
from abenext_engage.live_phone_policy import validate,permits
from abenext_engage.live_call_ledger import CALL_SID,TERMINAL

from abenext_engage.telephone_paths import LIVE,TEST
INCOMING,CONSENT,ARTIFACTS,STATUS=LIVE.incoming,LIVE.consent,LIVE.artifacts,LIVE.status

def hangup():
    root=Element("Response");SubElement(root,"Hangup");return tostring(root,encoding="unicode")

def prompt(route,artifacts=False,*,paths=LIVE):
    options=validate(route["settings"])
    base=origin(route["public_origin"])
    root=Element("Response")
    gather=SubElement(root,"Gather",input="dtmf",numDigits="1",timeout="8",action=base+(paths.artifacts if artifacts else paths.consent),method="POST",actionOnEmptyResult="true")
    if artifacts:
        items=[]
        if options["recording"]: items.append("audio recording")
        if options["transcript"]: items.append("transcript storage")
        if options["automatic_summary"]: items.append("AI summary generation from your transcript")
        text="This call requests "+", ".join(items)+". Records are retained for up to "+str(options["retention_days"])+" days. Press one to consent to all listed uses, or hang up to decline."
        ur="اس کال میں "+("آواز کی ریکارڈنگ، " if options["recording"] else "")+("گفتگو کی تحریر محفوظ کرنا، " if options["transcript"] else "")+("اے آئی خلاصہ بنانا، " if options["automatic_summary"] else "")+"شامل ہے۔ ریکارڈ زیادہ سے زیادہ "+str(options["retention_days"])+" دن محفوظ رہے گا۔ رضامندی کے لیے ایک دبائیں، انکار کے لیے کال بند کریں۔"
    else:
        text="This is an automated AI assistant. Your voice will be processed by our AI provider. Press one to agree to speak with AI, or hang up to decline."
        ur="یہ ایک خودکار اے آئی معاون ہے۔ آپ کی آواز اے آئی فراہم کنندہ کے ذریعے پراسیس ہوگی۔ رضامندی کے لیے ایک دبائیں، انکار کے لیے کال بند کریں۔"
    if paths==TEST:
        # First test participant must explicitly understand this English disclosure.
        # Agent conversation language remains unchanged; no unverified Urdu TTS.
        SubElement(gather,"Say").text="This is an authorized Abenext AI test. Your voice will be processed by an AI provider. No recording or transcript is stored by this app. Press one to agree, or hang up to decline."
    elif route["language"]!="English":
        voice=route.get("consent_tts_voice")
        if not isinstance(voice,str) or not voice or len(voice)>100:
            raise ValueError("Approved consent voice required for Urdu route")
        SubElement(gather,"Say",voice=voice).text=ur
    if paths!=TEST and route["language"]!="Urdu":
        SubElement(gather,"Say").text=text
    SubElement(root,"Hangup")
    return tostring(root,encoding="unicode")

class CallFlow:
    def __init__(self,ledger,load_authorized_route,validator_factory,*,paths=LIVE,load_terminal_route=None):
        if paths not in (LIVE,TEST):raise ValueError("Fixed namespace required")
        self.paths=paths
        self.load_terminal=load_terminal_route or load_authorized_route
        self.ledger=ledger
        self.load=load_authorized_route
        self.validator=validator_factory

    async def route(self):
        route=await asyncio.wait_for(self.load(),5)
        if route.get("authorized") is not True:
            raise ValueError("Live route not authorized")
        validate(route["settings"])
        origin(route["public_origin"])
        return route

    def signed(self,route,path,raw,signature):
        form=decode_form(raw)
        if not isinstance(signature,str) or not 1<=len(signature)<=128 or not self.validator(route).validate(route["public_origin"]+path,form,signature):
            raise ValueError("Signature invalid")
        if form.get("AccountSid")!=route["account_sid"] or not CALL_SID.fullmatch(form.get("CallSid","")):
            raise ValueError("Account or call mismatch")
        return form

    def match(self,route,form):
        direction=form.get("Direction")
        if direction=="inbound" and form.get("To")==route["calling_number"]:
            number=form.get("From");kind="incoming"
        elif direction=="outbound-api" and form.get("From")==route["calling_number"]:
            number=form.get("To");kind="outgoing"
        else:
            raise ValueError("Direction mismatch")
        if not permits(route["settings"],kind,number):
            raise ValueError("Peer not approved")
        return self.ledger.matched_call(form["CallSid"],route["digest"],number,kind)

    async def incoming(self,raw,signature):
        r=await self.route()
        x=signed_inbound(raw,signature,r["public_origin"],r["account_sid"],r["calling_number"],r["settings"],self.validator(r),path=self.paths.incoming)
        response=prompt(r,paths=self.paths)
        result=await asyncio.to_thread(self.ledger.reserve,x["request"],r["digest"],"incoming",x["number"],r["settings"])
        if not result["new"]:
            return hangup()
        await asyncio.to_thread(self.ledger.bind,x["request"],x["sid"])
        return response

    async def consent(self,raw,signature,artifacts=False):
        r=await self.route()
        form=self.signed(r,self.paths.artifacts if artifacts else self.paths.consent,raw,signature)
        row=await asyncio.to_thread(self.match,r,form)
        if form.get("Digits")!="1":
            return hangup()
        options=r["settings"]
        requested=any(options[k] for k in ("recording","transcript","automatic_summary"))
        if artifacts and not requested:
            return hangup()
        await asyncio.to_thread(self.ledger.advance_consent,row["request"],form["CallSid"],r["digest"],2 if artifacts else 1)
        if requested and not artifacts:
            return prompt(r,True,paths=self.paths)
        receipt=ConsentReceipt(form["CallSid"],r["digest"],True,options["recording"],options["transcript"],options["automatic_summary"])
        return await asyncio.to_thread(prepare_media,self.ledger,row["request"],form["CallSid"],r["digest"],receipt,options,r["public_origin"],artifact_service=True,media_path=self.paths.media)

    async def terminal(self,raw,signature):
        # A test runtime may reconcile its exact previously approved route
        # after stop/expiry. This loader is never used for new admission.
        r=await asyncio.wait_for(self.load_terminal(),5)
        if r.get("authorized") is not True:raise ValueError("Terminal route unavailable")
        form=self.signed(r,self.paths.status,raw,signature)
        row=await asyncio.to_thread(self.match,r,form)
        if form.get("CallStatus") not in TERMINAL:
            return False
        return await asyncio.to_thread(self.ledger.finish,row["request"],form["CallSid"],form["CallStatus"])

    async def outgoing(self,request_id,number,confirmation,create_call):
        """Requires authenticated operator and separately verified permission to contact recipient."""
        if confirmation!="AUTHORIZE_APPROVED_OUTGOING_CALL_AND_CHARGES":
            raise ValueError("Explicit operator authorization required")
        r=await self.route()
        if not isinstance(request_id,str) or not re.fullmatch(r"[0-9a-f]{32}",request_id):
            raise ValueError("Stable request identity required")
        body=prompt(r,paths=self.paths)
        request="out:"+request_id
        result=await asyncio.to_thread(self.ledger.reserve,request,r["digest"],"outgoing",number,r["settings"])
        if not result["new"]:
            return {"submitted":False,"duplicate":True}
        try:
            current=await self.route()
            if current["digest"]!=r["digest"]:
                raise ValueError("Approved route changed")
            sid=await asyncio.wait_for(create_call(to=number,from_=r["calling_number"],twiml=body,
                timeout=20,time_limit=r["settings"]["max_seconds"],record=False,
                status_callback=r["public_origin"]+self.paths.status,status_callback_method="POST",
                status_callback_event=["completed"]),25)
            await asyncio.to_thread(self.ledger.bind,request,sid)
            return {"submitted":True}
        except Exception:
            await asyncio.to_thread(self.ledger.uncertain,request)
            return {"submitted":False,"uncertain":True}
