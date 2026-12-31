"""Can Twilio reach the voice service? The site asks its own public address the same way.
Sends no key, number or call data; every answer below is a refusal, as it should be."""
import http.client
import json
import ssl

TEXT={
 "path":"Twilio cannot reach the voice service, so a call ends when the person presses 1. The web server (nginx) must pass /engage-live/ to it. Your server administrator adds this once.",
 "websocket":"Twilio cannot open the voice connection, so a call ends when the person presses 1. The web server (nginx) must allow WebSocket on /engage-live/media.",
}


def _ask(site,method,path,headers=None,body=None):
    link=http.client.HTTPSConnection(site,443,timeout=5,context=ssl.create_default_context())
    try:
        link.request(method,path,body=body,headers=headers or {})
        answer=link.getresponse()
        return answer.status,answer.read(2048)
    finally:link.close()


def problem(site,ask=_ask):
    """None when the path works, a code when it surely does not. A server that cannot open
    its own public address proves nothing about Twilio, so that is not reported."""
    try:
        status,body=ask(site,"GET","/engage-live/health")
        try:known=status==200 and json.loads(body).get("service")=="abenext-engage-media"
        except (ValueError,AttributeError):known=False
        if not known:return "path"
        status,body=ask(site,"POST","/engage-live/consent",{"Content-Type":"application/x-www-form-urlencoded"},"CallSid=check")
        if status!=403 or body!=b"Unavailable":return "path"
        status,_=ask(site,"GET","/engage-live/media",{"Connection":"Upgrade","Upgrade":"websocket","Sec-WebSocket-Version":"13","Sec-WebSocket-Key":"ZW5nYWdlLXBhdGhjaGVjaw=="})
        # The service refuses an unsigned upgrade with 403; without the upgrade it has no such page.
        return None if status==403 else "websocket"
    except (OSError,http.client.HTTPException):return None


def cached(site):
    import frappe
    key="abenext_engage_public_path"
    found=frappe.cache.get_value(key)
    if found is None:
        found=problem(site) or "ok"
        frappe.cache.set_value(key,found,expires_in_sec=600 if found=="ok" else 20)
    return None if found=="ok" else found
