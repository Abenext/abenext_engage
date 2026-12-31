"""Why the last call ended before the AI could talk: a safe code, and plain words for it.
Never holds numbers, keys, provider messages or anything said in a call."""

TEXT={
 "route":"The call settings could not be confirmed in time. Turn calling off and on again. If it repeats, the server is too slow or busy.",
 "changed":"The settings were changed during the call. Turn calling on again and call once more.",
 "signature":"The request from Twilio could not be verified. Save the Twilio Auth Token again, and check that this site opens on its usual https address.",
 "no_stream":"Twilio could not open the voice connection to this server. The server administrator must allow WebSocket on /engage-live/media.",
 "ai_key":"Google did not accept the Gemini key. Check it in AI Configuration.",
 "ai_quota":"The Gemini account has no quota or billing left. Check it in Google AI Studio.",
 "ai_model":"Google did not accept the chosen Gemini model or voice. Choose another in AI Configuration.",
 "ai_connect":"This server could not reach Google Gemini. Check its internet access, then call again.",
 "ai_ended":"Gemini ended the conversation early. Call again; if it repeats, check the Gemini account.",
 "consent":"The answer to the consent message could not be processed. Call again.",
 "other":"The call ended because of a problem on this server. The server administrator can see the step in the voice service log.",
}


def text(code):
    return TEXT.get(code,TEXT["other"]) if code else ""


def provider(exc):
    """Sort a Gemini failure. The provider's own words are read here and then dropped."""
    from websockets.exceptions import ConnectionClosed,InvalidHandshake
    close=getattr(exc,"rcvd",None)
    said=(getattr(close,"reason","") or "").lower() if isinstance(exc,ConnectionClosed) else ""
    status=getattr(getattr(exc,"response",None),"status_code",None)
    if "api key" in said or "api_key" in said or "permission" in said or status in (401,403):return "ai_key"
    if "quota" in said or "billing" in said or "exhausted" in said or "prepay" in said or "credit" in said or status==429:return "ai_quota"
    if "model" in said or "not found" in said or "not supported" in said or "voice" in said or status==404:return "ai_model"
    if isinstance(exc,ConnectionClosed):return "ai_ended"
    if isinstance(exc,(OSError,InvalidHandshake)):return "ai_connect"
    return None


def media(stage,exc):
    if stage in ("authorized_route","admission","media_ticket"):return "route"
    if stage=="route_recheck":return "route" if isinstance(exc,(TimeoutError,PermissionError)) else "changed"
    if stage=="carrier_signature":return "signature"
    if stage in ("websocket_upgrade","carrier_start"):return "no_stream"
    if stage=="ai_relay":return provider(exc) or ("ai_ended" if isinstance(exc,ValueError) else "other")
    return "other"
