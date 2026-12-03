"""Exercise the actual loopback service without a provider call."""
import argparse
import asyncio
import json
import sys
import urllib.request
import urllib.error
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from abenext_engage import __version__
from abenext_engage.live_runtime_policy import port,locked_health

async def socket_rejected(base):
    from websockets.asyncio.client import connect
    from websockets.exceptions import InvalidStatus
    try:
        async with connect(base.replace("http://","ws://")+"/engage-live/media",proxy=None,open_timeout=3,close_timeout=2):
            raise RuntimeError("Unexpected media acceptance")
    except InvalidStatus as exc:
        if exc.response.status_code!=403:
            raise

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--site",required=True);p.add_argument("--port",required=True,type=int)
    a=p.parse_args();base="http://127.0.0.1:"+str(port(a.port))
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(base+"/engage-live/health",timeout=3) as r:
        if json.loads(r.read(2048))!=locked_health(a.site,__version__):
            raise RuntimeError("Locked service identity mismatch")
    for path in ("incoming","consent","artifact-consent","status"):
        req=urllib.request.Request(base+"/engage-live/"+path,data=b"CallSid=invalid",headers={"Content-Type":"application/x-www-form-urlencoded"})
        try:
            with opener.open(req,timeout=3):
                raise RuntimeError("Unexpected webhook acceptance")
        except urllib.error.HTTPError as exc:
            if exc.code!=403: raise
    asyncio.run(socket_rejected(base))
    print(json.dumps({"locked_health":True,"unsigned_webhooks_rejected":4,"unsigned_media_rejected":True,"external_calls":0}))
if __name__=="__main__":main()
