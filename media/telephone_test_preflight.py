"""Fixed-origin metadata reads and Gemini session negotiation; cannot dial."""
import asyncio
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from abenext_engage.provider_test_policy import account_read
from abenext_engage.twilio_number_policy import number_read
from abenext_engage.gemini_telephone_session import connection,configure,setup

async def check(data,read_account=account_read,read_number=number_read,connect=connection,configure_ai=configure):
    c=data["carrier"];a=data["ai"]
    result={"carrier_account":False,"carrier_voice_number":False,"gemini_session":False}
    async with asyncio.timeout(42):
        result["carrier_account"]=(await asyncio.to_thread(read_account,c["sid"],c["token"])).get("state")=="Account access verified"
        if not result["carrier_account"]:return result
        result["carrier_voice_number"]=(await asyncio.to_thread(read_number,c["sid"],c["token"],c["calling_number"])).get("verified") is True
        if not result["carrier_voice_number"]:return result
        config=setup(a["model"],a["voice"],a["language"])
        config["setup"].pop("inputAudioTranscription",None)
        config["setup"].pop("outputAudioTranscription",None)
        async with connect(a["key"]) as ai:
            await configure_ai(ai,config)
        result["gemini_session"]=True
    return result

if __name__=="__main__":
    try:
        raw=sys.stdin.read(16385)
        if len(raw)>16384:raise ValueError("Payload too large")
        print(json.dumps(asyncio.run(check(json.loads(raw)))))
    except Exception:
        print(json.dumps({"carrier_account":False,"carrier_voice_number":False,"gemini_session":False}))
