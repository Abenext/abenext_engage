"""Loopback-only synthetic HTTP acceptance service. Never expose through a proxy.

Fixed fictional fixtures, no Frappe access, provider requests, real customer
messages, arbitrary knowledge, or credentials. Not a production webhook server.
"""
import argparse
import hashlib
import hmac
import json
import re
import secrets
from pathlib import Path
from tempfile import TemporaryDirectory
from wsgiref.simple_server import make_server, WSGIRequestHandler
from abenext_engage.channel_intake import decode,MAX_BODY
from abenext_engage.channel_rehearsal import fixture
from abenext_engage.channel_inbox import rehearsal_event,enqueue,process,TEXT
from abenext_engage.channel_budget import private_lock

CHANNELS=("whatsapp","messenger","instagram","telegram")
SOURCE={"status":"Ready for Preview","language":"English","source_type":"FAQ","question":TEXT,"content":"This is a fictional local test reply."}
HTML=b"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Abenext Engage local chat test</title><link rel="stylesheet" href="/style.css"><script src="/widget.js" defer></script></head><body><main><h1>Abenext Engage</h1><p>Local fictional chat test. No customer messages, AI requests or external delivery.</p><section aria-label="Test chat"><p id="status" role="status">Ready</p><button id="send">Send fictional test message</button><button id="replay" disabled>Replay last message</button></section></main></body></html>"""
CSS=b"body{font:16px system-ui;background:#f3f5f8;margin:0;color:#182333}main{max-width:520px;margin:48px auto;padding:24px}section{background:white;border:1px solid #dce2ea;border-radius:12px;padding:20px}button{padding:12px;margin:4px;border-radius:8px;border:1px solid #becada;background:#fff;color:#182333}button:disabled{opacity:.5}"
JS=b"""(()=>{const send=document.getElementById('send'),replay=document.getElementById('replay'),status=document.getElementById('status');let id=null,busy=false;async function submit(newEvent){if(busy)return;if(newEvent)id='TEST-'+Array.from(crypto.getRandomValues(new Uint8Array(12)),x=>x.toString(16).padStart(2,'0')).join('');if(!id)return;busy=true;send.disabled=true;replay.disabled=true;try{const r=await fetch('/widget',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({event_id:id})});const x=await r.json();status.textContent=r.ok?(x.duplicate?'Replay: ':'Test reply: ')+x.answer:'Test unavailable';}catch(_){status.textContent='Result uncertain; replay same event.';}finally{busy=false;send.disabled=false;replay.disabled=false;}}send.addEventListener('click',()=>submit(true));replay.addEventListener('click',()=>submit(false));})();"""

def application(private,secret,port):
    if not isinstance(secret,str) or not re.fullmatch(r"[A-Za-z0-9_-]{32,128}",secret):
        raise ValueError("Random isolated secret required")
    host="127.0.0.1:"+str(port)
    key=hashlib.sha256(("loopback:"+secret).encode()).digest()
    def app(env,start):
        def response(code,data,kind="application/json"):
            body=json.dumps(data,separators=(",",":")).encode() if kind=="application/json" else data
            start(code,[("Content-Type",kind),("Content-Length",str(len(body))),("Cache-Control","no-store"),("X-Content-Type-Options","nosniff"),("Content-Security-Policy","default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")])
            return [body]
        if env.get("REMOTE_ADDR")!="127.0.0.1" or env.get("HTTP_HOST")!=host or any(env.get(k) for k in ("HTTP_X_FORWARDED_FOR","HTTP_FORWARDED","HTTP_X_FORWARDED_HOST")):
            return response("403 Forbidden",{"error":"Loopback only"})
        path=env.get("PATH_INFO")
        method=env.get("REQUEST_METHOD")
        if method=="GET" and path in ("/","/widget.js","/style.css"):
            body,kind={"/":(HTML,"text/html; charset=utf-8"),"/widget.js":(JS,"application/javascript"),"/style.css":(CSS,"text/css")}[path]
            return response("200 OK",body,kind)
        channel=path.removeprefix("/callback/") if isinstance(path,str) and path.startswith("/callback/") else None
        if method!="POST" or (path!="/widget" and channel not in CHANNELS):
            return response("404 Not Found",{"error":"Unknown test route"})
        try:
            length=int(env.get("CONTENT_LENGTH") or "0")
            if not 0<length<=MAX_BODY or env.get("CONTENT_TYPE")!="application/json" or env.get("HTTP_TRANSFER_ENCODING"):
                raise ValueError("Invalid request")
            raw=env["wsgi.input"].read(length)
            if len(raw)!=length:
                raise ValueError("Incomplete request")
            if path=="/widget":
                if env.get("HTTP_ORIGIN")!="http://"+host:
                    return response("403 Forbidden",{"error":"Same-origin required"})
                payload=json.loads(raw)
                if not isinstance(payload,dict) or set(payload)!={"event_id"}:
                    raise ValueError("Invalid test event")
                channel="website"
                event_id=payload["event_id"]
            else:
                signature=env.get("HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN","") if channel=="telegram" else env.get("HTTP_X_HUB_SIGNATURE_256","")
                records=decode(channel,raw,signature,secret,"123")
                # Exact synthetic fixture only; do not store arbitrary real payloads.
                if json.loads(raw)!=fixture(channel,TEXT) or len(records)!=1:
                    raise ValueError("Only fixed synthetic callbacks accepted")
                event_id="TEST-"+hashlib.sha256(records[0]["event_id"].encode()).hexdigest()[:32]
            record=rehearsal_event(key,channel,"website" if channel=="website" else "123","a"*64,event_id,"fixture-v1","English")
            with private_lock(private,"engage-loopback.lock"):
                entry,duplicate=enqueue(private,record)
                entry=process(private,record,SOURCE)
            return response("200 OK",{"accepted":True,"duplicate":duplicate,"state":entry["state"],"answer":SOURCE["content"],"external_dispatches":0})
        except (ValueError,TypeError,KeyError,UnicodeError,RecursionError):
            return response("400 Bad Request",{"error":"Invalid synthetic callback"})
        except Exception:
            return response("503 Service Unavailable",{"error":"Local inbox unavailable; reconcile same event"})
    return app

class QuietHandler(WSGIRequestHandler):
    def log_message(self,*args):
        pass

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port",type=int,default=8765)
    parser.add_argument("--confirm-local-test",action="store_true")
    args=parser.parse_args()
    if not args.confirm_local_test or not 1024<=args.port<=65535:
        parser.error("Explicit local test confirmation and unprivileged port required")
    with TemporaryDirectory(prefix="engage-local-test-") as private:
        secret=secrets.token_urlsafe(32)
        # Synthetic secret only; never reuse any provider secret.
        with make_server("127.0.0.1",args.port,application(Path(private),secret,args.port),handler_class=QuietHandler) as server:
            print("Local test: http://127.0.0.1:"+str(args.port)+"/",flush=True)
            print("Synthetic callback secret for this process only: "+secret,flush=True)
            server.serve_forever()

if __name__=="__main__":
    main()
