"""Interactive encrypted cloud speech credentials; isolated review gate only."""
import getpass,json,sys,warnings
from abenext_engage.provider_credentials import gate,private_dir
from abenext_engage.announcement_draft_storage import read_cipher,store_cipher
from abenext_engage.announcement_cloud_speech import validate_credentials
from abenext_engage.e1_policy import attempt_lock

def path(provider):
    names={"Google Cloud":"google","Amazon Polly":"polly"}
    if provider not in names:raise ValueError("Unknown cloud speech provider")
    return private_dir()/("engage-announcement-"+names[provider]+".enc")

def load(provider):
    from frappe.utils.password import decrypt
    return validate_credentials(provider,json.loads(decrypt(read_cipher(path(provider)))))

def configure(provider,region=None,confirmation=None):
    gate()
    if confirmation!="CONFIGURE_ISOLATED_ANNOUNCEMENT_SPEECH" or not sys.stdin.isatty():
        raise RuntimeError("Interactive isolated speech credential setup required")
    from frappe.utils.password import encrypt
    with attempt_lock(private_dir()):
        with warnings.catch_warnings():
            warnings.simplefilter("error",getpass.GetPassWarning)
            if provider=="Google Cloud":
                raw=getpass.getpass("Service account JSON on one line (hidden): ")
                if len(raw)>12000:raise ValueError("Credential size limit")
                c={"service_account":json.loads(raw)}
            elif provider=="Amazon Polly":
                c={"region":region,"access_key":getpass.getpass("AWS access key ID (hidden): "),
                   "secret_key":getpass.getpass("AWS secret access key (hidden): ")}
            else:raise ValueError("Unsupported cloud speech provider")
        c=validate_credentials(provider,c)
        store_cipher(path(provider),encrypt(json.dumps(c,separators=(",",":"))))
        if load(provider)!=c:raise ValueError("Credential read-back not confirmed")
    return {"configured":True,"provider":provider,"live_enabled":False}
