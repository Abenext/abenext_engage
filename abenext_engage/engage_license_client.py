"""Reference client checks for Abenext licensing API v2.

Connect, Engage, CRM and Studio use this logic (copied or vendored unchanged) so that every
application signs requests and judges entitlements and grants the same way. Depends only on
`cryptography`. No network calls here: the application does the HTTP request and passes the
reply in.
"""

from __future__ import annotations

import base64
import datetime as dt
import hashlib
import hmac
import json
import secrets
import time
from dataclasses import dataclass

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

CLOCK_SKEW = 300  # seconds allowed between client and server clocks


def canonical(obj) -> bytes:
	"""The exact bytes that are signed: sorted keys, no spaces, ASCII only, UTF-8."""
	return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def digest(text: str) -> str:
	return hashlib.sha256(text.encode("utf-8")).hexdigest()


def scope_digest(kind: str, value: str) -> str:
	"""Digest of a local scope, e.g. scope_digest("company", "Example Trading LLC")."""
	return digest(f"{kind}:{value}")


# ----------------------------------------------------------------------------- outgoing requests
def signed_request(body: dict, licence_id: str, secret: str) -> tuple[bytes, dict]:
	"""Return (raw_body, headers) for an HMAC-signed v2 request. Adds timestamp and nonce if missing."""
	body = dict(body)
	body.setdefault("timestamp", int(time.time()))
	body.setdefault("nonce", secrets.token_urlsafe(18))
	raw = canonical(body)
	headers = {
		"Content-Type": "application/json",
		"X-Abenext-Licence": licence_id,
		"X-Abenext-Product": body["product"],
		"X-Abenext-Signature": hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest(),
	}
	return raw, headers


# ------------------------------------------------------------------------------- signed replies
class LicenceCheckError(Exception):
	"""The reply can't be trusted. Treat as 'no valid entitlement/grant'."""


def verify_envelope(envelope: dict, trusted_keys: dict[str, str], expected_type: str) -> dict:
	"""Verify an Ed25519-signed envelope and return its payload.

	trusted_keys maps kid -> base64 public key, shipped with the app release and updated from the
	keys endpoint. A key ID starting with "test-" must never be in a production build.
	"""
	try:
		if envelope.get("alg") != "Ed25519":
			raise LicenceCheckError("Unsupported algorithm.")
		key = trusted_keys.get(envelope.get("kid"))
		if not key:
			raise LicenceCheckError("Unknown signing key.")
		payload = envelope["payload"]
		Ed25519PublicKey.from_public_bytes(base64.b64decode(key)).verify(
			base64.b64decode(envelope["signature"]), canonical(payload)
		)
	except (InvalidSignature, KeyError, TypeError, ValueError) as exc:
		raise LicenceCheckError("Signature verification failed.") from exc
	if payload.get("type") != expected_type or payload.get("version") != 2 or payload.get("iss") != "abenext.com":
		raise LicenceCheckError("Not a v2 %s from abenext.com." % expected_type)
	return payload


@dataclass(frozen=True)
class Installation:
	product: str
	site_domain: str
	installation_id: str


@dataclass(frozen=True)
class LicenceState:
	state: str  # "active", "grace" or "read_only"
	reason: str | None  # why read-only, or None
	needs_refresh: bool  # refresh_after has passed
	renew_reminder: bool  # in grace: show renewal reminders
	revocation_epoch: int


def _same_installation(payload: dict, me: Installation):
	if (payload.get("product"), payload.get("site_domain"), payload.get("installation_id"), payload.get("aud")) != (
		me.product,
		me.site_domain,
		me.installation_id,
		me.installation_id,
	):
		raise LicenceCheckError("Issued for a different product, site or installation.")


def evaluate_entitlement(
	envelope: dict | None, trusted_keys: dict[str, str], me: Installation, now: float | None = None,
	last_seen_issued_at: int = 0,
) -> LicenceState:
	"""Decide what the application may do right now. Works offline from the last stored entitlement.

	Read-only when there is no valid entitlement, it was issued for someone else, the clock went back
	before an entitlement already seen, the offline period ended, or the signed dates say grace is over.
	"""
	now = time.time() if now is None else now
	if not envelope:
		return LicenceState("read_only", "no_entitlement", True, False, 0)
	try:
		p = verify_envelope(envelope, trusted_keys, "entitlement")
		_same_installation(p, me)
	except LicenceCheckError:
		return LicenceState("read_only", "invalid_entitlement", True, False, 0)

	epoch = int(p["revocation_epoch"])
	if now + CLOCK_SKEW < max(int(p["issued_at"]), int(last_seen_issued_at)):
		return LicenceState("read_only", "clock_invalid", True, False, epoch)
	if now > int(p["offline_valid_until"]):
		return LicenceState("read_only", "entitlement_stale", True, False, epoch)
	if p["state"] == "read_only":
		return LicenceState("read_only", p.get("read_only_reason") or "expired", now >= p["refresh_after"], False, epoch)

	today = dt.datetime.fromtimestamp(now, dt.timezone.utc).date()
	if today > dt.date.fromisoformat(p["grace_until"]):
		return LicenceState("read_only", "expired", True, False, epoch)
	in_grace = today > dt.date.fromisoformat(p["paid_through"])
	return LicenceState("grace" if in_grace else "active", None, now >= p["refresh_after"], in_grace, epoch)


def check_grant(
	envelope: dict, trusted_keys: dict[str, str], me: Installation, *, feature: str, action: str, operation_id: str,
	scope: str, payload: str, current_epoch: int, now: float | None = None,
) -> dict:
	"""Verify a grant immediately before the external action. Raises LicenceCheckError to fail closed."""
	now = time.time() if now is None else now
	p = verify_envelope(envelope, trusted_keys, "grant")
	_same_installation(p, me)
	if (p["feature"], p["action"], p["operation_id"]) != (feature, action, operation_id):
		raise LicenceCheckError("Grant is for a different operation.")
	if p["scope_digest"] != scope or p["payload_digest"] != payload:
		raise LicenceCheckError("Grant scope or payload doesn't match this operation.")
	if not (p["issued_at"] - CLOCK_SKEW <= now <= p["expires_at"]):
		raise LicenceCheckError("Grant expired or not yet valid.")
	if int(p["revocation_epoch"]) < int(current_epoch):
		raise LicenceCheckError("Grant was issued before a revocation.")
	return p


# Legacy adapter retained during migration; v2 is implemented below.
"""Proposed Central Server grant exchange. No telephone or provider actions."""
import base64
import hashlib
import hmac
import secrets
import time
import json
import re
import urllib.request
from urllib.parse import urlsplit
from abenext_engage.live_authorization_policy import verify_grant,check_settings

ENDPOINT="/api/method/abenext_server.api.process"

def origin(value):
    if not isinstance(value,str) or len(value)>253:
        raise ValueError("Configured HTTPS central origin required")
    u=urlsplit(value)
    if u.scheme!="https" or not u.hostname or u.username or u.password or u.port not in (None,443) or u.path or u.query or u.fragment:
        raise ValueError("Exact HTTPS origin required")
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9.-]+",u.hostname) or "." not in u.hostname:
        raise ValueError("Central hostname required")
    return value

def credentials(key,secret):
    if any(not isinstance(x,str) or not re.fullmatch(r"[A-Za-z0-9_-]{10,128}",x) for x in (key,secret)):
        raise ValueError("Invalid dedicated API credentials")
    return {"key":key,"secret":secret}

def decode(value,size):
    if not isinstance(value,str) or len(value)>256:
        raise ValueError("Invalid encoded key or signature")
    result=base64.b64decode(value,validate=True)
    if len(result)!=size:
        raise ValueError("Invalid key or signature length")
    return result

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def accept_response(data,key,site,digest,settings,*,now=None):
    if not isinstance(data,dict) or set(data)!={"message"} or not isinstance(data["message"],dict):
        raise ValueError("Invalid central response")
    reply=data["message"]
    if set(reply)!={"ok","grant","signature"} or reply["ok"] is not True:
        raise ValueError("Grant refused")
    grant=verify_grant(reply["grant"],decode(reply["signature"],64),decode(key,32),site,digest,now=now)
    import datetime as dt
    if dt.datetime.fromisoformat(grant["expires"])-dt.datetime.fromisoformat(grant["not_before"])>dt.timedelta(minutes=5):
        raise ValueError("Short-lived central grant required")
    check_settings(grant,settings)
    return grant

def fetch_grant(central,key,auth,site,digest,settings):
    url=origin(central)+ENDPOINT
    decode(key,32)
    token=credentials(auth["key"],auth["secret"])
    body=json.dumps({"site_url":site,"task":"engage.grant","timestamp":int(time.time()),
                     "nonce":secrets.token_hex(24),"payload":{"route_digest":digest}},separators=(",",":")).encode()
    signature=hmac.new(token["secret"].encode("utf-8"),body,hashlib.sha256).hexdigest()
    req=urllib.request.Request(url,data=body,headers={"Content-Type":"application/json","Accept":"application/json",
                              "X-Abenext-License":token["key"],"X-Abenext-Signature":signature},method="POST")
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    with opener.open(req,timeout=8) as res:
        raw=res.read(16385)
        if res.status!=200 or len(raw)>16384:raise ValueError("Invalid grant response")
    data=json.loads(raw)
    message=data.get("message") if isinstance(data,dict) else None
    if not isinstance(message,dict) or message.get("ok") is not True:
        raise ValueError("Central license refused")
    result=message.get("result")
    if not isinstance(result,dict) or set(result)!={"grant","signature"}:
        raise ValueError("Invalid signed central grant")
    return accept_response({"message":{"ok":True,**result}},key,site,digest,settings)


# Licensing API v2 transport. The reference checks below are vendored unchanged
# from abenext-platform 1b410ca8bdb40be78e38c7e80c684715acc229e9.
# Legacy functions above are retained for migration compatibility ONLY.
V2_BASE = "https://abenext.com/api/method/abenext_server.api_v2."

def v2_request(endpoint, body=None, auth=None):
    import urllib.error
    if endpoint not in ("activate","entitlement","grant","settle","keys","catalogue"):
        raise ValueError("Unknown licensing endpoint")
    if endpoint in ("keys","catalogue"):
        if body is not None or auth is not None:raise ValueError("Unexpected public endpoint arguments")
        request=urllib.request.Request(V2_BASE+endpoint,headers={"Accept":"application/json"},method="GET")
    else:
        if endpoint=="activate":
            if auth is not None:raise ValueError("Activation is not HMAC signed")
            raw=canonical(body);headers={"Content-Type":"application/json"}
        else:
            raw,headers=signed_request(body,auth["licence_id"],auth["signing_secret"])
        if len(raw)>65536:raise ValueError("Request too large")
        request=urllib.request.Request(V2_BASE+endpoint,data=raw,headers={**headers,"Accept":"application/json"},method="POST")
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    try:
        response=opener.open(request,timeout=8)
    except urllib.error.HTTPError as exc:
        response=exc
    with response:
        raw=response.read(262145)
        if len(raw)>262144:raise ValueError("Response too large")
        status=response.code
    reply=json.loads(raw)
    message=reply.get("message") if isinstance(reply,dict) else None
    if not isinstance(message,dict):raise ValueError("Invalid licensing response")
    if status>=500 or (not 200<=status<300 and message.get("ok") is not False):
        raise ValueError("Unconfirmed licensing response")
    return message

def v2_trusted_keys(rows):
    if not isinstance(rows,list) or not 1<=len(rows)<=32:raise ValueError("Invalid key catalogue")
    result={}
    for row in rows:
        kid=row["kid"]
        if not re.fullmatch(r"[a-z0-9-]{4,40}",kid) or kid.startswith("test-"):
            continue
        if row["alg"]!="Ed25519" or row["status"] not in ("active","retiring") or kid in result:
            raise ValueError("Invalid key catalogue")
        decode(row["public_key"],32)
        result[kid]=row["public_key"]
    if not result:raise ValueError("No production keys")
    return result
