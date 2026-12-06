"""Bounded official Google Cloud and AWS Polly review adapters.

SDKs are optional operator-installed dependencies. Explicit credentials only;
no ambient credential discovery, alternate endpoints, or automatic retries.
"""
import hashlib,io,re,wave
from abenext_engage.announcement_manager_policy import validate,ROLES
from abenext_engage.transfer_media import wav_frames

def validate_credentials(provider,c):
    if not isinstance(c,dict):raise ValueError("Dedicated credential required")
    if provider=="Google Cloud":
        if set(c)!={"service_account"} or not isinstance(c["service_account"],dict):raise ValueError("Service account required")
        a=c["service_account"]
        if a.get("type")!="service_account" or a.get("token_uri")!="https://oauth2.googleapis.com/token":
            raise ValueError("Fixed Google token origin required")
        if a.get("universe_domain","googleapis.com")!="googleapis.com":
            raise ValueError("Unsupported Google universe")
        fields=("client_email","private_key","project_id")
        if any(not isinstance(a.get(k),str) or not a[k] for k in fields):
            raise ValueError("Incomplete service account")
        if len(a["private_key"])>8192 or not a["private_key"].startswith("-----BEGIN PRIVATE KEY-----"):
            raise ValueError("Invalid service account key")
        if not re.fullmatch(r"[A-Za-z0-9_.+-]+@[A-Za-z0-9.-]+\.iam\.gserviceaccount\.com",a["client_email"]):
            raise ValueError("Dedicated Google service account email required")
        return {"service_account":{"type":"service_account","token_uri":"https://oauth2.googleapis.com/token",
                 **{k:a[k] for k in fields}}}
    if provider=="Amazon Polly":
        if set(c)!={"region","access_key","secret_key"}:raise ValueError("Exact AWS credential required")
        if not all(isinstance(v,str) for v in c.values()):raise ValueError("Invalid AWS credential")
        if not re.fullmatch(r"(?:us|eu|ap|ca|sa|me|af|il|mx)-(?:[a-z]+-)+[1-9]",c["region"]):
            raise ValueError("Supported AWS commercial region required")
        if not re.fullmatch(r"AKIA[A-Z0-9]{16}",c["access_key"]) or not re.fullmatch(r"[A-Za-z0-9/+=]{40}",c["secret_key"]):
            raise ValueError("Dedicated IAM key required")
        return dict(c)
    raise ValueError("Unsupported cloud adapter")

def plan(settings,role,credential):
    s=validate(settings)
    c=validate_credentials(s["provider"],credential)
    if role not in ROLES:raise ValueError("Exact saved announcement required")
    locale,voice=s["locale"],s["voice"]
    if not re.fullmatch(r"[a-z]{2,3}-(?:[A-Z][a-z]{3}-)?[A-Z]{2}",locale):
        raise ValueError("Explicit provider language code required")
    if s["provider"]=="Google Cloud":
        if not re.fullmatch(re.escape(locale)+r"-[A-Za-z0-9-]{1,90}",voice):raise ValueError("Matching Google voice ID required")
        payload={"input":{"text":s["scripts"][role]},"voice":{"language_code":locale,"name":voice},
                 "audio_config":{"audio_encoding":"LINEAR16","sample_rate_hertz":8000}}
    else:
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9-]{0,59}",voice):raise ValueError("Exact Polly voice ID required")
        payload={"Text":s["scripts"][role],"TextType":"text","VoiceId":voice,
                 "LanguageCode":locale,"Engine":"neural","OutputFormat":"pcm","SampleRate":"8000"}
    return c,payload

def google_call(c,payload):
    from google.cloud import texttospeech
    from google.oauth2 import service_account
    credentials=service_account.Credentials.from_service_account_info(c["service_account"],
        scopes=["https://www.googleapis.com/auth/cloud-platform"])
    with texttospeech.TextToSpeechClient(credentials=credentials,client_options={"api_endpoint":"texttospeech.googleapis.com"}) as client:
        response=client.synthesize_speech(request=payload,retry=None,timeout=12)
        return bytes(response.audio_content)

def polly_call(c,payload):
    import boto3
    from botocore.config import Config
    session=boto3.session.Session(aws_access_key_id=c["access_key"],aws_secret_access_key=c["secret_key"],region_name=c["region"])
    with session.client("polly",endpoint_url="https://polly."+c["region"]+".amazonaws.com",
        config=Config(connect_timeout=4,read_timeout=12,retries={"total_max_attempts":1},proxies={})) as client:
        response=client.synthesize_speech(**payload)
        stream=response["AudioStream"]
        try:
            if response.get("ContentType")!="audio/pcm":raise ValueError("Unexpected Polly response")
            raw=stream.read(320001)
        finally:stream.close()
    if not isinstance(raw,bytes) or not 2<=len(raw)<=320000 or len(raw)%2:raise ValueError("Invalid PCM duration")
    out=io.BytesIO()
    with wave.open(out,"wb") as w:
        w.setparams((1,2,8000,0,"NONE","not compressed"));w.writeframes(raw)
    return out.getvalue()

def generate(settings,role,credential,*,google=google_call,polly=polly_call):
    c,payload=plan(settings,role,credential)
    raw=(google if settings["provider"]=="Google Cloud" else polly)(c,payload)
    digest=hashlib.sha256(raw).hexdigest()
    wav_frames(raw,digest)
    with wave.open(io.BytesIO(raw),"rb") as w:seconds=w.getnframes()/8000
    return {"sha256":digest,"seconds":seconds,"audio":raw,"approved":False}
