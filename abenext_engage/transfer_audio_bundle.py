"""Owner-reviewed audio bundle, bound to exact site, route and transfer mapping.

A manifest digest binds the reviewed text and WAV bytes. It is not a signed
transfer grant. Only the existing independently authorized admission adapter
may supply an approved digest; no browser input or implicit approval.
"""
import hashlib
import hmac
import json
from abenext_engage.live_call_ledger import DIGEST,Denied
from abenext_engage.live_runtime_policy import site_name
from abenext_engage.transfer_carrier_plan import mapping_digest
from abenext_engage.transfer_draft_policy import validate
from abenext_engage.transfer_review_flow import ANNOUNCEMENTS
from abenext_engage.transfer_consent_assets import load_private_wav

ENGLISH={
    "human_requested":"Certainly. I am transferring your call to our representative.",
    "unrecognized":"I am sorry I did not understand you. I am transferring your call to our representative.",
    "no_answer":"Our representative can better assist you with this matter. I am transferring your call.",
    "complex_query":"Our representative can better assist you with this matter. I am transferring your call.",
}
LANGUAGES=("English","Urdu","English + Urdu")

def scripts(settings,language):
    cfg=validate(settings)
    if not cfg["enabled"] or language not in LANGUAGES:
        raise Denied("Enabled transfer and supported language required")
    out={"hold":"Original or separately licensed instrumental hold music; no speech."}
    for reason in cfg["triggers"]:
        name="announcement" if reason=="human_requested" else "announcement_"+reason
        out[name]=(ENGLISH[reason] if language=="English" else ANNOUNCEMENTS[reason] if language=="Urdu"
            else ENGLISH[reason]+" "+ANNOUNCEMENTS[reason])
    return out

def review(private,ctx,language,manifest):
    """Validate exact files and return metadata and bytes, never approve."""
    cfg=validate(ctx["settings"])
    site=site_name(ctx["public_origin"].removeprefix("https://"))
    if ctx["public_origin"]!="https://"+site:raise Denied("Exact public origin required")
    route=ctx["digest"]
    mapping=ctx["mapping_digest"]
    if (not isinstance(route,str) or not DIGEST.fullmatch(route)
            or not isinstance(mapping,str) or not DIGEST.fullmatch(mapping)
            or not hmac.compare_digest(mapping_digest(cfg,ctx["mapping"]),mapping)):
        raise Denied("Exact route and mapping required")
    text=scripts(cfg,language)
    if not isinstance(manifest,dict) or set(manifest)!={"site","route_digest","mapping_digest","language","assets"}:
        raise Denied("Exact audio manifest required")
    if (manifest["site"],manifest["route_digest"],manifest["mapping_digest"],manifest["language"])!=(site,route,mapping,language):
        raise Denied("Audio manifest identity mismatch")
    entries=manifest["assets"]
    if not isinstance(entries,dict) or set(entries)!=set(text):
        raise Denied("All and only configured announcement and hold assets required")
    assets={}
    metadata={}
    seen=set()
    for role in sorted(text):
        entry=entries[role]
        if not isinstance(entry,dict) or set(entry)!={"filename","sha256"}:
            raise Denied("Exact WAV reference required")
        if not isinstance(entry["filename"],str) or entry["filename"] in seen:
            raise Denied("Distinct approved audio filenames required")
        seen.add(entry["filename"])
        raw=load_private_wav(private,entry["filename"],entry["sha256"])
        assets[role]=(raw,entry["sha256"])
        metadata[role]={**entry,"text":text[role]}
    digest=hashlib.sha256(json.dumps({"schema":1,"site":site,"route_digest":route,
        "mapping_digest":mapping,"language":language,"assets":metadata},sort_keys=True,
        ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
    return {"manifest_digest":digest,"assets":metadata,"owner_approval_verified":False},assets

def approved_assets(private,ctx,language,manifest,owner_digest):
    report,assets=review(private,ctx,language,manifest)
    if (not isinstance(owner_digest,str) or not DIGEST.fullmatch(owner_digest)
            or not hmac.compare_digest(report["manifest_digest"],owner_digest)):
        raise Denied("Independent approval of the exact reviewed audio bundle required")
    return assets
