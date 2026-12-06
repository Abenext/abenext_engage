"""Dedicated isolated Azure review credential; no live calling authorization."""
import getpass
import json
import sys
import warnings
from abenext_engage.provider_credentials import gate,private_dir,read_cipher,store_cipher
from abenext_engage.e1_policy import attempt_lock
from abenext_engage.announcement_synthesis import credentials

def path():return private_dir()/"engage-announcement-azure.enc"

def load():
    from frappe.utils.password import decrypt
    return credentials(**json.loads(decrypt(read_cipher(path()))))

def configure(region,confirmation=None):
    gate()
    if confirmation!="CONFIGURE_ISOLATED_ANNOUNCEMENT_SPEECH" or not sys.stdin.isatty():
        raise RuntimeError("Interactive isolated speech credential setup required")
    from frappe.utils.password import encrypt
    with attempt_lock(private_dir()):
        with warnings.catch_warnings():
            warnings.simplefilter("error",getpass.GetPassWarning)
            key=getpass.getpass("Azure Speech resource key (hidden): ")
        c=credentials(region,key)
        store_cipher(path(),encrypt(json.dumps(c,separators=(",",":"))))
        if load()!=c:raise ValueError("Credential read-back not confirmed")
    return {"configured":True,"live_enabled":False}

def provider_path(provider):
    names={"OpenAI":"openai","ElevenLabs":"elevenlabs"}
    if provider not in names:raise ValueError("Unsupported review provider")
    return private_dir()/("engage-announcement-"+names[provider]+".enc")

def load_provider(provider):
    if provider=="Microsoft Azure":return load()
    if provider in ("Google Cloud","Amazon Polly"):
        from abenext_engage.announcement_cloud_credentials import load as cloud_load
        return cloud_load(provider)
    from frappe.utils.password import decrypt
    from abenext_engage.announcement_multi_speech import validate_key
    return {"key":validate_key(decrypt(read_cipher(provider_path(provider))))}

def configure_provider(provider,confirmation=None):
    gate()
    if confirmation!="CONFIGURE_ISOLATED_ANNOUNCEMENT_SPEECH" or not sys.stdin.isatty():
        raise RuntimeError("Interactive isolated speech credential setup required")
    from frappe.utils.password import encrypt
    from abenext_engage.announcement_multi_speech import validate_key
    p=provider_path(provider)
    with attempt_lock(private_dir()):
        with warnings.catch_warnings():
            warnings.simplefilter("error",getpass.GetPassWarning)
            key=validate_key(getpass.getpass("Dedicated speech resource key (hidden): "))
        store_cipher(p,encrypt(key))
        if load_provider(provider)!={"key":key}:raise ValueError("Credential read-back not confirmed")
    return {"configured":True,"provider":provider,"live_enabled":False}
