"""Opt-in bounded conference waiting media service.

Only a trusted independently authorized conference owner can provide an
active immutable reservation and independently verified waiting status.
No conference creation, participant dispatch, or default route admission.
"""
import asyncio
import hmac
import re
import time
from xml.etree.ElementTree import Element,SubElement,tostring
from abenext_engage.inbound_policy import decode_form
from abenext_engage.live_call_ledger import CALL_SID,DIGEST,Denied
from abenext_engage.live_media_service import origin
from abenext_engage.transfer_consent_assets import load_private_wav
from abenext_engage.conference_hold_review import HOLD_HASH

WAIT="/engage-live/conference-wait"
AUDIO="/engage-live/hold-audio/"
NONCE=re.compile(r"[0-9a-f]{32}")
ACCOUNT=re.compile(r"AC[0-9a-fA-F]{32}")

class ConferenceWait:
    def __init__(self,private,load_context,validator_factory,stop_check):
        self.private=private
        self.load=load_context
        self.validator=validator_factory
        self.stop=stop_check

    async def context(self,minimum):
        if self.stop():raise Denied("Conference stopped")
        ctx=await asyncio.wait_for(self.load(),5)
        if (not isinstance(ctx,dict) or ctx.get("conference_authorized") is not True
                or ctx.get("waiting_verified") is not True or ctx.get("hold_approved") is not True
                or ctx.get("hold_hash")!=HOLD_HASH
                or not isinstance(ctx.get("parent_sid"),str) or not CALL_SID.fullmatch(ctx["parent_sid"])
                or not isinstance(ctx.get("account_sid"),str) or not ACCOUNT.fullmatch(ctx["account_sid"])
                or not isinstance(ctx.get("digest"),str) or not DIGEST.fullmatch(ctx["digest"])
                or not isinstance(ctx.get("room_nonce"),str) or not NONCE.fullmatch(ctx["room_nonce"])
                or type(ctx.get("deadline")) not in (int,float)
                or not minimum<=ctx["deadline"]-time.time()<=90 or self.stop()):
            raise Denied("Current approved waiting reservation required")
        origin(ctx["public_origin"])
        return ctx

    async def wait(self,raw,signature):
        ctx=await self.context(17)
        form=decode_form(raw)
        base=origin(ctx["public_origin"])
        if (not isinstance(signature,str) or not 1<=len(signature)<=128
                or not self.validator(ctx).validate(base+WAIT,form,signature)
                or form.get("CallSid")!=ctx["parent_sid"]
                or form.get("AccountSid")!=ctx["account_sid"]):
            raise Denied("Signed exact waiting parent required")
        # Verify the approved local file before offering another loop.
        await asyncio.to_thread(load_private_wav,self.private,"hold-soft-piano-v1.wav",HOLD_HASH)
        if await self.context(17)!=ctx:raise Denied("Waiting reservation changed")
        root=Element("Response")
        SubElement(root,"Play",loop="1").text=base+AUDIO+ctx["room_nonce"]+"/"+HOLD_HASH+".wav"
        SubElement(root,"Redirect",method="POST").text=base+WAIT
        return tostring(root,encoding="unicode")

    async def audio(self,nonce,filename):
        ctx=await self.context(15)
        if (not isinstance(nonce,str) or not NONCE.fullmatch(nonce)
                or not hmac.compare_digest(nonce,ctx["room_nonce"])
                or filename!=HOLD_HASH+".wav"):
            raise Denied("Exact scoped hold asset required")
        raw=await asyncio.to_thread(load_private_wav,self.private,"hold-soft-piano-v1.wav",HOLD_HASH)
        if await self.context(15)!=ctx:raise Denied("Waiting reservation changed")
        return raw
