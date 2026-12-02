"""Allowlisted technical evidence summary; never export provider IDs or transcripts."""
import json
import math
import statistics

from abenext_engage.e1_policy import TERMINAL
from abenext_engage.call_artifacts import metadata
from abenext_engage.usage_policy import call_meter


def number(value, upper):
    if type(value) not in (int, float) or not 0 <= value <= upper or not math.isfinite(value):
        return None
    return value


def summarize(raw):
    if not isinstance(raw, str) or len(raw) > 2_000_000:
        return {"evidence_available": False, "owner_acceptance": "pending"}
    try:
        data = json.loads(raw)
    except (ValueError, TypeError):
        data = None
    if not isinstance(data, dict):
        return {"evidence_available": False, "owner_acceptance": "pending"}
    status = data.get("carrier_status")
    status = status if isinstance(status, str) and status in TERMINAL else "unknown"
    latency = data.get("latency_ms")
    samples = []
    if isinstance(latency, list):
        samples = [v for v in latency[:1000] if number(v, 300000) is not None]
    duration = data.get("duration_seconds")
    if isinstance(duration, str) and duration.isascii() and duration.isdecimal() and len(duration) <= 5:
        duration = int(duration)
    artifacts = metadata(data) if "artifact_metadata" not in data else metadata_from_stored(data["artifact_metadata"])
    return {
        "artifact_metadata": artifacts,
        "evidence_available": True,
        "ai_provider": data.get("ai_provider") if data.get("ai_provider") in ("OpenAI","Google Gemini") else "unknown",
        "input_frames":number(data.get("input_frames"),1_000_000),
        "completed_turns":number(data.get("completed_turns"),1000),
        "acknowledged_frames":number(data.get("acknowledged_frames"),1_000_000),
        "direction": data.get("direction") if data.get("direction") in ("inbound","outbound") else "unknown",
        "carrier_status": status,
        "duration_seconds": number(duration, 3600),
        "audio_frames": number(data.get("audio_frames"), 1_000_000),
        "interruptions": number(data.get("interruptions"), 10000),
        "latency_samples": len(samples),
        "median_server_turn_ms": statistics.median(samples) if samples else None,
        "stop_requested": data.get("stop_requested") is True,
        "runtime_error_reported": bool(data.get("error")),
        "cost_validation": "manual_reconciliation_required",
        "bilingual_quality": "manual_review_required",
        "commitment_accuracy": "manual_review_required",
        "owner_acceptance": "pending",
    }


def metadata_from_stored(value):
    if not isinstance(value,dict):
        return metadata({})
    result=metadata(value)
    count=value.get("transcript_entries")
    result["transcript_entries"]=count if type(count) is int and 0<=count<=100 else None
    return result


def database_evidence(data):
    """Store only bounded technical evidence; raw transcript stays private."""
    if not isinstance(data,dict):
        return {}
    status=data.get("carrier_status")
    latency=data.get("latency_ms")
    duration=data.get("duration_seconds")
    if isinstance(duration,str) and duration.isascii() and duration.isdecimal() and len(duration)<=5:
        duration=int(duration)
    return {"ai_provider":data.get("ai_provider") if data.get("ai_provider") in ("OpenAI","Google Gemini") else "unknown",
            "input_frames":number(data.get("input_frames"),1_000_000),
            "completed_turns":number(data.get("completed_turns"),1000),
            "acknowledged_frames":number(data.get("acknowledged_frames"),1_000_000),
            "direction":data.get("direction") if data.get("direction") in ("inbound","outbound") else "unknown","carrier_status":status if isinstance(status,str) and status in TERMINAL else "unknown",
            "audio_frames":number(data.get("audio_frames"),1_000_000),
            "duration_seconds":number(duration,3600),
            "interruptions":number(data.get("interruptions"),10000),
            "latency_ms":[x for x in latency[:1000] if number(x,300000) is not None] if isinstance(latency,list) else [],
            "stop_requested":data.get("stop_requested") is True,
            "error":bool(data.get("error")),
            "artifact_metadata":metadata(data),"test_usage":call_meter(data)}
