"""Private call artifacts and automatic bounded review draft. No external actions."""
import asyncio
import io
import time
import wave
from abenext_engage.call_artifacts import ULAW_TABLE
from abenext_engage.ai_review_policy import draft

def wav(data):
    if not data: return None
    output=io.BytesIO()
    with wave.open(output,"wb") as audio:
        audio.setnchannels(1);audio.setsampwidth(2);audio.setframerate(8000)
        audio.writeframes(b"".join(ULAW_TABLE[x] for x in data))
    return output.getvalue()

def finalize_media(ledger,request,options,bridge,relay_ok):
    bridge.flush_transcript()
    tracks=bridge.tracks.buffers if options["recording"] and bridge.tracks else {}
    metrics={"relay_completed":relay_ok is True,"input_frames":bridge.received,"output_frames":bridge.sent,
             "turns":bridge.turns,"interruptions":bridge.interruptions,"stop_requested":bridge.stop_requested,
             "recording_truncated":bool(bridge.tracks and bridge.tracks.truncated),
             "setup_latency_ms":getattr(bridge,"setup_latency_ms",None),
             "first_audio_after_setup_ms":getattr(bridge,"first_audio_latency_ms",None)}
    ledger.close_media(request,time.time()+options["retention_days"]*86400,
        bridge.transcript if options["transcript"] else None,wav(tracks.get("tester")),wav(tracks.get("agent_sent")),
        options["automatic_summary"] and relay_ok,metrics)

async def summary_tick(ledger,load_route,provider,*,licensed=False):
    route=await asyncio.wait_for(load_route(),5)
    if route.get("authorized") is not True or route["settings"]["automatic_summary"] is not True:
        return False
    job=await asyncio.to_thread(ledger.claim_summary,route["digest"])
    if not job: return False
    request,entries,expiry=job
    result=None
    try:
        if not isinstance(entries,list) or not 1<=len(entries)<=100: raise ValueError("Transcript unavailable")
        lines=[]
        for entry in entries:
            if entry.get("role") not in ("tester","agent") or not isinstance(entry.get("text"),str) or len(entry["text"])>2000:
                raise ValueError("Invalid transcript")
            lines.append(entry["role"]+": "+entry["text"])
        if not any(x.startswith("tester: ") for x in lines) or len("\n".join(lines))>10000:
            raise ValueError("No usable caller transcript")
        if time.time()>=expiry: raise ValueError("Transcript expired")
        current=await asyncio.wait_for(load_route(),5)
        if current.get("authorized") is not True or current["digest"]!=route["digest"]: raise ValueError("Route changed")
        answer=await asyncio.wait_for(provider(current,"\n".join(lines),request=request) if licensed else provider(current,"\n".join(lines)),50 if licensed else 25)
        if route.get("commitment_drafts") is True:
            from abenext_engage.live_commitment_policy import encode_review
            if current.get("commitment_drafts") is not True:raise ValueError("Commitment consent scope changed")
            result=encode_review(answer,entries)
        else:
            result=draft(answer)
    except Exception:
        pass
    if route.get("commitment_drafts") is True:
        await asyncio.to_thread(ledger.save_summary,request,result,commitment_scope=True)
    else:
        await asyncio.to_thread(ledger.save_summary,request,result)
    return result is not None
