"""Internal media asset preparation and acknowledged playback.

Requires an already authenticated stream and exclusive ownership of the
carrier receive/send loop. No connection creation, dial or entitlement code.
"""
import asyncio
import hashlib
import hmac
import io
import re
import secrets
import wave
from abenext_engage.rtp_media import encode_pcm
from abenext_engage.gemini_telephone_session import encode

def wav_frames(data,approved_hash):
    """Prepare owner-approved mono PCM16 8 kHz audio, at most 20 seconds."""
    if (not isinstance(data,bytes) or not 44<=len(data)<=330000
            or not isinstance(approved_hash,str) or not re.fullmatch(r"[0-9a-f]{64}",approved_hash)
            or not hmac.compare_digest(hashlib.sha256(data).hexdigest(),approved_hash)):
        raise ValueError("Exact approved audio required")
    with wave.open(io.BytesIO(data),"rb") as w:
        if (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getcomptype())!=(1,2,8000,"NONE"):
            raise ValueError("Mono PCM16 8 kHz required")
        n=w.getnframes()
        if not 1<=n<=160000:
            raise ValueError("Audio duration limit")
        pcm=w.readframes(n)
        if len(pcm)!=2*n:raise ValueError("Incomplete audio")
    pcm+=bytes((-len(pcm))%320)
    return tuple(encode_pcm(pcm[i:i+320],0) for i in range(0,len(pcm),320))

async def play(carrier,stream,frames,stop_check,*,timeout):
    """Send bounded audio and wait for the exact final mark.

    Caller must first quiesce the prior media producer and clear stale output.
    The caller must own the authenticated stream exclusively throughout this
    operation. No input speech is retained or forwarded during playback.
    Cancellation, timeout, clear, stop and malformed events never confirm
    completion. A successful mark is transport evidence, not consent.
    """
    if (not isinstance(stream,str) or not re.fullmatch(r"MZ[0-9a-fA-F]{32}",stream)
            or not isinstance(frames,tuple) or not 1<=len(frames)<=1000
            or any(not isinstance(x,bytes) or len(x)!=160 for x in frames)
            or type(timeout) not in (int,float) or not 0<timeout<=25
            or not callable(stop_check)):
        raise ValueError("Bounded exclusive playback required")
    marker="handover-"+secrets.token_hex(16)
    completed=False
    async def send():
        for i in range(0,len(frames),10):
            if stop_check():raise PermissionError("Playback stopped")
            await carrier.send_json({"event":"media","streamSid":stream,
                "media":{"payload":encode(b"".join(frames[i:i+10]))}})
            await asyncio.sleep(0.2)
        if stop_check():raise PermissionError("Playback stopped")
        await carrier.send_json({"event":"mark","streamSid":stream,"mark":{"name":marker}})
    async def receive(sender):
        while True:
            if stop_check():raise PermissionError("Playback stopped")
            event=await carrier.receive_json()
            if not isinstance(event,dict) or event.get("streamSid")!=stream:
                raise ValueError("Playback stream mismatch")
            kind=event.get("event")
            if kind in ("stop","clear") or (kind=="dtmf" and event.get("dtmf",{}).get("digit")=="0"):
                raise PermissionError("Playback interrupted")
            if kind=="mark" and event.get("mark",{}).get("name")==marker:
                await sender
                if stop_check():raise PermissionError("Playback stopped")
                return True
    async def monitor():
        while True:
            if stop_check():raise PermissionError("Playback stopped")
            await asyncio.sleep(.1)
    tasks=[]
    try:
        async with asyncio.timeout(timeout):
            sender=asyncio.create_task(send())
            receiver=asyncio.create_task(receive(sender))
            guard=asyncio.create_task(monitor())
            tasks=[sender,receiver,guard]
            active=set(tasks)
            while active:
                done,active=await asyncio.wait(active,return_when=asyncio.FIRST_COMPLETED)
                for t in done:t.result()
                if receiver in done:
                    # Recheck the local stop switch at the actual success
                    # boundary, even if the matching mark won the task race.
                    if stop_check():
                        raise PermissionError("Playback stopped")
                    completed=True
                    return True
    finally:
        for t in tasks:
            if not t.done():t.cancel()
        await asyncio.gather(*tasks,return_exceptions=True)
        if not completed:
            try:
                await asyncio.wait_for(carrier.send_json({"event":"clear","streamSid":stream}),.5)
            except Exception:pass
