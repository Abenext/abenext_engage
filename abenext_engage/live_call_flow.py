"""Internal operator-owned call control service. No default authorization or startup."""
import asyncio
import re
from xml.etree.ElementTree import Element,SubElement,tostring
from urllib.parse import urlsplit
from abenext_engage.live_media_service import ConsentReceipt,prepare_media,origin
from abenext_engage.live_webhook_policy import signed_inbound
from abenext_engage.inbound_policy import decode_form
from abenext_engage.live_phone_policy import validate,permits
from abenext_engage.live_call_ledger import CALL_SID,TERMINAL

INCOMING="/engage-live/incoming"
CONSENT="/engage-live/consent"
ARTIFACTS="/engage-live/artifact-consent"
STATUS="/engage-live/status"
# A call to another country needs several seconds before the phone starts to ring.
RING_SECONDS=45

def hangup():
    root=Element("Response");SubElement(root,"Hangup");return tostring(root,encoding="unicode")

def opening_prompt(route,direction):
    """Welcome, notice and menu in one message. Read twice, then the call ends."""
    from abenext_engage import call_opening,spoken_urdu
    validate(route["settings"])
    voice=route.get("consent_tts_voice")
    if route.get("consent_language",route["language"])!="English" and (not isinstance(voice,str) or not voice or len(voice)>100):
        raise ValueError("Approved consent voice required for Urdu route")
    hindi=spoken_urdu.reads_devanagari(voice)
    root=Element("Response")
    for _ in range(2):
        gather=SubElement(root,"Gather",input="dtmf",numDigits="1",timeout="6",action=origin(route["public_origin"])+CONSENT,method="POST")
        for language,text in call_opening.messages(route,direction,devanagari=hindi):
            if language=="english":SubElement(gather,"Say",spoken_urdu.english(route.get("voice"))).text=text
            else:SubElement(gather,"Say",{"voice":voice,**({"language":spoken_urdu.LOCALE} if hindi else {})}).text=text
    SubElement(root,"Hangup")
    return tostring(root,encoding="unicode")

def prompt(route,artifacts=False,direction="incoming"):
    from abenext_engage.call_opening import one_message
    if one_message(route) and not artifacts:return opening_prompt(route,direction)
    options=validate(route["settings"])
    base=origin(route["public_origin"])
    root=Element("Response")
    gather=SubElement(root,"Gather",input="dtmf",numDigits="1",timeout="8",action=base+(ARTIFACTS if artifacts else CONSENT),method="POST",actionOnEmptyResult="true")
    if artifacts:
        items=[]
        if options["recording"]: items.append("audio recording")
        if options["transcript"]: items.append("transcript storage")
        if options["automatic_summary"]: items.append("AI summary generation from your transcript")
        text="This call requests "+", ".join(items)+". Records are retained for up to "+str(options["retention_days"])+" days. Press one to consent to all listed uses, or hang up to decline."
        if route.get("commitment_drafts") is True:
            text=text.replace("Press one to consent", "AI may identify agreed callback details for staff review and create internal tasks after review. Approved task details may remain in business records after the transcript expires. Press one to consent")
        ur="اس کال میں "+("آواز کی ریکارڈنگ، " if options["recording"] else "")+("گفتگو کی تحریر محفوظ کرنا، " if options["transcript"] else "")+("اے آئی خلاصہ بنانا، " if options["automatic_summary"] else "")+"شامل ہے۔ ریکارڈ زیادہ سے زیادہ "+str(options["retention_days"])+" دن محفوظ رہے گا۔ رضامندی کے لیے ایک دبائیں، انکار کے لیے کال بند کریں۔"
        if route.get("commitment_drafts") is True:
            ur=ur.replace("رضامندی کے لیے ایک دبائیں", "اے آئی طے شدہ اگلی کال کی تفصیلات تجویز کر سکتا ہے۔ عملے کی منظوری کے بعد اندرونی کام بن سکتا ہے اور منظور شدہ تفصیلات گفتگو کی تحریر کی مدت ختم ہونے کے بعد بھی کاروباری ریکارڈ میں رہ سکتی ہیں۔ رضامندی کے لیے ایک دبائیں")
    else:
        company=route.get("company_name") or ""
        text=("This is the automated AI assistant of "+company if company else "This is an automated AI assistant")+". Your voice will be processed by our AI provider. Press one to agree to speak with AI, or hang up to decline."
        ur=("السلام علیکم۔ یہ "+company+" کا اے آئی معاون ہے" if company else "یہ ایک خودکار اے آئی معاون ہے")+"۔ آپ کی آواز اے آئی فراہم کنندہ کے ذریعے پراسیس ہوگی۔ رضامندی کے لیے ایک دبائیں، انکار کے لیے کال بند کریں۔"
    if route.get("public_search") is True:
        if artifacts or route.get("consent_audio"):
            raise ValueError("Public-search disclosure requires a separate AI-only route")
        text="This is an automated AI assistant for public questions. Your voice is processed by our AI provider, and public search queries may be sent to Google Search. Do not share personal, confidential or account information. Press one to agree, or hang up to decline."
        ur="یہ عوامی معلومات کے لیے خودکار اے آئی معاون ہے۔ آپ کی آواز اے آئی فراہم کنندہ پراسیس کرے گا، اور عوامی سوالات گوگل سرچ کو بھیجے جا سکتے ہیں۔ ذاتی یا خفیہ معلومات نہ بتائیں۔ رضامندی کے لیے ایک دبائیں، انکار کے لیے کال بند کریں۔"
    language=route.get("consent_language",route["language"])
    audio=route.get("consent_audio")
    if audio is not None:
        from abenext_engage.live_urdu_consent import url_for
        if artifacts or language!="Urdu" or any(options[k] for k in ("recording","transcript","automatic_summary")):
            raise ValueError("Fixed Urdu AI-only consent required")
        SubElement(gather,"Play").text=url_for(urlsplit(base).hostname,audio)
        SubElement(root,"Hangup")
        return tostring(root,encoding="unicode")
    if language!="English":
        voice=route.get("consent_tts_voice")
        if not isinstance(voice,str) or not voice or len(voice)>100:
            raise ValueError("Approved consent voice required for Urdu route")
        from abenext_engage import spoken_urdu
        if spoken_urdu.reads_devanagari(voice):
            say=SubElement(gather,"Say",voice=voice,language=spoken_urdu.LOCALE)
            say.text=(spoken_urdu.records(options,route.get("commitment_drafts") is True) if artifacts
                      else spoken_urdu.assistant(route.get("public_search") is True,route.get("company_name") or ""))
        else:SubElement(gather,"Say",voice=voice).text=ur
    if language!="Urdu":
        from abenext_engage.spoken_urdu import english
        SubElement(gather,"Say",english(route.get("voice"))).text=text
    SubElement(root,"Hangup")
    return tostring(root,encoding="unicode")

class CallFlow:
    def __init__(self,ledger,load_authorized_route,validator_factory,*,claim_call=None):
        self.ledger=ledger
        self.load=load_authorized_route
        self.validator=validator_factory
        self.claim_call=claim_call
        # The key each caller pressed, until the voice stream opens; one call at a time.
        self.picked={}
        self.again=set()

    async def route(self):
        route=await asyncio.wait_for(self.load(),9)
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
        x=signed_inbound(raw,signature,r["public_origin"],r["account_sid"],r["calling_number"],r["settings"],self.validator(r))
        response=prompt(r)
        result=await asyncio.to_thread(self.ledger.reserve,x["request"],r["digest"],"incoming",x["number"],r["settings"])
        if not result["new"]:
            return hangup()
        await asyncio.to_thread(self.ledger.bind,x["request"],x["sid"])
        if self.claim_call is not None:
            try:await self.claim_call(x["request"],"incoming",r["digest"],x["number"],None)
            except Exception:
                await asyncio.to_thread(self.ledger.uncertain,x["request"])
                return hangup()
        return response

    async def consent(self,raw,signature,artifacts=False):
        r=await self.route()
        form=self.signed(r,ARTIFACTS if artifacts else CONSENT,raw,signature)
        row=await asyncio.to_thread(self.match,r,form)
        if self.claim_call is not None:
            await asyncio.to_thread(self.ledger.require_central_claim,row["request"],r["digest"])
        options=r["settings"]
        from abenext_engage import call_opening
        if call_opening.one_message(r) and not artifacts:
            sid,direction=form["CallSid"],"incoming" if form.get("Direction")=="inbound" else "outgoing"
            option=call_opening.chosen(r,direction,form.get("Digits"))
            if option is None:
                # A wrong key: hear the choices once more, then the call ends.
                if sid in self.again:return hangup()
                self.again={sid}
                return prompt(r,direction=direction)
            await asyncio.to_thread(self.ledger.advance_consent,row["request"],sid,r["digest"],1)
            # The one message named every use, so the one key agrees to all of them.
            if any(options[k] for k in ("recording","transcript","automatic_summary")):
                await asyncio.to_thread(self.ledger.advance_consent,row["request"],sid,r["digest"],2)
            self.picked={sid:(direction,option)}
            receipt=ConsentReceipt(sid,r["digest"],True,options["recording"],options["transcript"],options["automatic_summary"])
            return await asyncio.to_thread(prepare_media,self.ledger,row["request"],sid,r["digest"],receipt,options,r["public_origin"],artifact_service=True,language=r["language"],announce=False)
        if form.get("Digits")!="1":
            return hangup()
        requested=any(options[k] for k in ("recording","transcript","automatic_summary"))
        if artifacts and not requested:
            return hangup()
        await asyncio.to_thread(self.ledger.advance_consent,row["request"],form["CallSid"],r["digest"],2 if artifacts else 1)
        if requested and not artifacts:
            return prompt(r,True)
        receipt=ConsentReceipt(form["CallSid"],r["digest"],True,options["recording"],options["transcript"],options["automatic_summary"])
        return await asyncio.to_thread(prepare_media,self.ledger,row["request"],form["CallSid"],r["digest"],receipt,options,r["public_origin"],artifact_service=True,language=r["language"],voice=r.get("voice"))

    async def terminal(self,raw,signature):
        r=await self.route()
        form=self.signed(r,STATUS,raw,signature)
        row=await asyncio.to_thread(self.match,r,form)
        if form.get("CallStatus") not in TERMINAL:
            return False
        value=form.get("CallDuration")
        duration=int(value) if isinstance(value,str) and value.isascii() and value.isdecimal() and len(value)<=5 and int(value)<=86400 else None
        await asyncio.to_thread(self.ledger.observe_carrier,row["request"],form["CallSid"],form["CallStatus"],duration)
        return await asyncio.to_thread(self.ledger.finish,row["request"],form["CallSid"],form["CallStatus"])

    async def outgoing(self,request_id,number,confirmation,create_call=None,*,carrier=None,purpose=None):
        """Requires authenticated operator and separately verified permission to contact recipient."""
        if confirmation!="AUTHORIZE_APPROVED_OUTGOING_CALL_AND_CHARGES":
            raise ValueError("Explicit operator authorization required")
        r=await self.route()
        if not isinstance(request_id,str) or not re.fullmatch(r"[0-9a-f]{32}",request_id):
            raise ValueError("Stable request identity required")
        body=prompt(r,direction="outgoing")
        request="out:"+request_id
        extra={"purpose":purpose} if purpose is not None else {}
        result=await asyncio.to_thread(self.ledger.reserve,request,r["digest"],"outgoing",number,r["settings"],**extra)
        if not result["new"]:
            return {"submitted":False,"duplicate":True}
        try:
            current=await self.route()
            if current["digest"]!=r["digest"]:
                raise ValueError("Approved route changed")
            submit=create_call if carrier is None else lambda **kw:carrier.submit(request,r["digest"],**kw)
            if submit is None:raise PermissionError("Authorized carrier adapter required")
            sid=await asyncio.wait_for(submit(to=number,from_=r["calling_number"],twiml=body,
                timeout=RING_SECONDS,time_limit=r["settings"]["max_seconds"],record=False,
                status_callback=r["public_origin"]+STATUS,status_callback_method="POST",
                status_callback_event=["completed"]),45)
            await asyncio.to_thread(self.ledger.bind,request,sid)
            return {"submitted":True}
        except Exception as exc:
            import logging
            from abenext_engage.call_problems import text
            from abenext_engage.live_carrier import Refused
            logging.getLogger("uvicorn.error").warning("Engage outgoing call not submitted: %s",type(exc).__name__)
            if isinstance(exc,Refused):
                await asyncio.to_thread(self.ledger.release_lost,request)
                return {"submitted":False,"uncertain":False,"reason":text(str(exc))}
            if carrier is not None and request not in carrier.sent:
                # Nothing left this server: free the line at once.
                await asyncio.to_thread(self.ledger.release_lost,request)
                return {"submitted":False,"uncertain":False,"reason":text("licence" if isinstance(exc,PermissionError) and "grant" in str(exc) else "not_sent")}
            await asyncio.to_thread(self.ledger.uncertain,request)
            return {"submitted":False,"uncertain":True}
