"""Internal exclusive-stream audio integration; not a registered consent path."""
import asyncio
from abenext_engage.transfer_consent_assets import consent_frames,hold_frames,keypad_choice
from abenext_engage.transfer_media import play
from abenext_engage.transfer_carrier_plan import resume_permitted

async def play_hold(carrier,stream,audio,approved_digest,stop_check):
    """Play one approved bounded hold asset and verify the exact final mark."""
    frames=hold_frames(audio,approved_digest)
    return await play(carrier,stream,frames,stop_check,timeout=25)

async def urdu_consent(carrier,stream,settings,stage,audio,approved_digest,stop_check):
    """Approved prompt then explicit DTMF, on an independently owned stream.

    This does not write a consent receipt or allow AI before consent.
    Audio/choice stages must be separately authorized and persisted by the
    actual carrier integration. No speech inference, transcript or upload.
    """
    frames=consent_frames(settings,stage,audio,approved_digest)
    if await play(carrier,stream,frames,stop_check,timeout=25) is not True:
        return "unconfirmed"
    async def wait_choice():
        while not stop_check():
            event=await carrier.receive_json()
            if not isinstance(event,dict) or event.get("streamSid")!=stream:
                return "unconfirmed"
            if event.get("event") in ("stop","clear"):return "unconfirmed"
            if event.get("event")=="dtmf":
                digit=event.get("dtmf",{}).get("digit")
                if digit=="0":return "unconfirmed"
                return keypad_choice(stage,digit,playback_confirmed=True,stopped=stop_check())
        return "unconfirmed"
    try:
        async with asyncio.timeout(8):
            task=asyncio.create_task(wait_choice())
            try:
                while not task.done():
                    if stop_check():return "unconfirmed"
                    await asyncio.sleep(.05)
                return task.result() if not stop_check() else "unconfirmed"
            finally:
                if not task.done():task.cancel()
                await asyncio.gather(task,return_exceptions=True)
    except (TimeoutError,ValueError,TypeError,AttributeError):
        return "unconfirmed"

async def resume_fresh(load_evidence,start_session):
    """Call only after independent release proof; never reuse a media ticket.

    start_session is the trusted fresh-session admission and ownership
    implementation, not a default network connector. No parent ownership
    or consent is inferred here.
    """
    evidence=await asyncio.wait_for(load_evidence(),5)
    if not isinstance(evidence,dict) or not resume_permitted(**evidence):
        return False
    if await asyncio.wait_for(load_evidence(),5)!=evidence:return False
    return await asyncio.wait_for(start_session(),5) is True
