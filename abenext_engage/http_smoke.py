"""Real localhost HTTP smoke for the fixed fictional callback/widget service."""
import hashlib
import hmac
import http.client
import json
import secrets
import tempfile
import threading
from pathlib import Path
from wsgiref.simple_server import make_server
from abenext_engage.local_chat_http import application,QuietHandler,CHANNELS
from abenext_engage.channel_rehearsal import fixture
from abenext_engage.channel_inbox import TEXT

def run():
    with tempfile.TemporaryDirectory(prefix="engage-http-smoke-") as folder:
        secret=secrets.token_urlsafe(32)
        # Bind before constructing app so host pin matches ephemeral port.
        with make_server("127.0.0.1",0,lambda env,start:[],handler_class=QuietHandler) as server:
            port=server.server_port
            server.set_app(application(Path(folder),secret,port))
            thread=threading.Thread(target=server.serve_forever,kwargs={"poll_interval":0.05},daemon=True)
            thread.start()
            def req(path,body=None,headers=None):
                connection=http.client.HTTPConnection("127.0.0.1",port,timeout=2)
                try:
                    connection.request("GET" if body is None else "POST",path,body=body,headers=headers or {})
                    response=connection.getresponse()
                    return response.status,response.read(65537)
                finally:
                    connection.close()
            try:
                code,raw=req("/")
                if code!=200 or b"Abenext Engage" not in raw:
                    raise RuntimeError("Widget page failed")
                payload=json.dumps({"event_id":"TEST-HTTP"}).encode()
                headers={"Content-Type":"application/json","Origin":f"http://127.0.0.1:{port}"}
                if req("/widget",payload,{"Content-Type":"application/json"})[0]!=403:
                    raise RuntimeError("Widget origin rejection failed")
                for duplicate in (False,True):
                    code,raw=req("/widget",payload,headers)
                    if code!=200 or json.loads(raw)["duplicate"] is not duplicate:
                        raise RuntimeError("Widget replay failed")
                for channel in CHANNELS:
                    raw=json.dumps(fixture(channel,TEXT)).encode()
                    headers={"Content-Type":"application/json"}
                    if req("/callback/"+channel,raw,headers)[0]!=400:
                        raise RuntimeError("Callback authentication rejection failed")
                    headers["X-Telegram-Bot-Api-Secret-Token" if channel=="telegram" else "X-Hub-Signature-256"]=secret if channel=="telegram" else "sha256="+hmac.new(secret.encode(),raw,hashlib.sha256).hexdigest()
                    for duplicate in (False,True):
                        code,body=req("/callback/"+channel,raw,headers)
                        if code!=200 or json.loads(body)["duplicate"] is not duplicate or json.loads(body)["external_dispatches"]!=0:
                            raise RuntimeError("Callback replay failed")
                return {"channels":len(CHANNELS),"widget":True,"replay":True,"invalid_auth_rejected":True,"external_dispatches":0}
            finally:
                server.shutdown()
                thread.join(timeout=3)
