"""Authenticated resumed-media callback offer; no new call or entitlement.

The injected loader must independently verify the original active peer and
current permission to offer a callback, and return owner-approved audio
bound to the exact UTC appointment and text. DTMF 1 accepts, 2 declines,
0 or stream stop ends the call. Silence does not create a callback.
"""
import asyncio
import datetime as dt
import hashlib
import hmac
import json
import math
import time
from abenext_engage.live_artifact_crypto import unseal
from abenext_engage.live_call_ledger import Denied,DIGEST
from abenext_engage.live_phone_policy import valid_number,permits
from abenext_engage.transfer_history import append_observation,record_callback_evidence
from abenext_engage.transfer_media import play,wav_frames

def offer_text(due_at,language):
    if type(due_at) not in (int,float) or not math.isfinite(due_at) or due_at!=int(due_at):
        raise Denied("Exact integer UTC appointment required")
    stamp=dt.datetime.fromtimestamp(due_at,dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    if language=="Urdu":
        return "ہمارا نمائندہ ابھی دستیاب نہیں ہے۔ کیا ہم آپ کو "+stamp+" پر اسی نمبر پر واپس کال کر سکتے ہیں؟ اجازت کے لیے ایک، انکار کے لیے دو دبائیں۔"
    if language in ("English","English + Urdu"):
        return "Our representative is unavailable. May we call you back at "+stamp+" on this same number? Press one to agree or two to decline."
    raise Denied("Unsupported callback language")

def approval_digest(due_at,language,audio):
    if not isinstance(audio,bytes):raise Denied("Approved WAV required")
    text=offer_text(due_at,language)
    return hashlib.sha256(json.dumps({"text":text,"due_at":due_at,"language":language,
        "wav_sha256":hashlib.sha256(audio).hexdigest()},sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()

def _previous(ledger,request):
    with ledger.transaction() as db:
        row=db.execute("SELECT payload,expires FROM live_transfer_history WHERE request=?",(request,)).fetchone()
        if not row or row["expires"]<=time.time():raise Denied("Transfer history unavailable")
        data=json.loads(unseal(ledger.private,request,"transfer_history",row["payload"]))
        if data["events"][-1]["event"] not in ("busy","no_answer","failed","unavailable"):
            raise Denied("No eligible failed transfer")
        return data["reason"],len(data["events"]),data["events"][-1]["event"]

async def offer_callback(ledger,ws,request,sid,stream,route,load,deadline,stop):
    """Run before opening the resumed AI connection; authenticated stream only.

    Loader returns None to skip, or exact {peer,due_at,audio,approval_digest}.
    No callback is scheduled until a separately received explicit digit 1.
    A missing confirmation, expired deadline or changed policy fails closed.
    """
    if stop():return "stopped"
    context=await asyncio.wait_for(load(request,route),5)
    if context is None:return "skipped"
    if not isinstance(context,dict) or set(context)!={"peer","due_at","audio","approval_digest"}:
        raise Denied("Exact approved callback offer required")
    peer,when,raw,digest=(context[k] for k in ("peer","due_at","audio","approval_digest"))
    if (not valid_number(peer) or not permits(route["settings"],"outgoing",peer)
            or not isinstance(digest,str) or not DIGEST.fullmatch(digest)
            or not hmac.compare_digest(approval_digest(when,route["language"],raw),digest)
            or not time.time()+90<=when<=time.time()+86400):
        raise Denied("Approved callback appointment unavailable")
    frames=wav_frames(raw,hashlib.sha256(raw).hexdigest())
    if deadline-asyncio.get_running_loop().time()<len(frames)*.02+12:return "skipped"
    reason,seq,event=await asyncio.to_thread(_previous,ledger,request)
    if stop() or await asyncio.wait_for(load(request,route),5)!=context:return "stopped"
    if deadline-asyncio.get_running_loop().time()<len(frames)*.02+10:return "skipped"
    if await play(ws,stream,frames,stop,timeout=25) is not True or stop():return "stopped"
    if event!="unavailable":
        seq+=1
        await asyncio.to_thread(append_observation,ledger,request,sid,route["digest"],reason,"unavailable",seq)
    seq+=1
    await asyncio.to_thread(record_callback_evidence,ledger,request,sid,route["digest"],reason,seq,peer,
        evidence="callback_offer_completed",due_at=when)
    async def receive():
        while not stop():
            event=await ws.receive_json()
            if not isinstance(event,dict) or event.get("streamSid")!=stream:return "stopped"
            if event.get("event") in ("stop","clear"):return "stopped"
            if event.get("event")=="dtmf":
                digit=event.get("dtmf",{}).get("digit")
                if digit=="0":return "stopped"
                if digit in ("1","2"):return digit
        return "stopped"
    task=asyncio.create_task(receive())
    try:
        async with asyncio.timeout(min(8,max(.01,deadline-asyncio.get_running_loop().time()))):
            while not task.done():
                if stop():return "stopped"
                await asyncio.sleep(.05)
            choice=task.result()
    except TimeoutError:
        return "unconfirmed"
    finally:
        if not task.done():task.cancel()
        await asyncio.gather(task,return_exceptions=True)
    if choice=="stopped" or stop():return "stopped"
    if await asyncio.wait_for(load(request,route),5)!=context or stop() or asyncio.get_running_loop().time()>=deadline:return "stopped"
    await asyncio.to_thread(record_callback_evidence,ledger,request,sid,route["digest"],reason,seq+1,peer,
        evidence="callback_accepted" if choice=="1" else "callback_declined")
    return "accepted" if choice=="1" else "declined"
