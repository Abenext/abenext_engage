"""Private encrypted test credentials. No HTTP input of secrets and no runtime routing."""
import getpass
import json
import os
import stat
import sys
import tempfile
import warnings
from pathlib import Path
import frappe
from abenext_engage.agent_policy import valid_id
from abenext_engage.e1_policy import attempt_lock
from abenext_engage.provider_test_policy import allowed, validate_credentials, account_read, CONFIRM

DT="ABX Engage Voice Provider"
CONFIG_CONFIRM="ISOLATED_TEST_CREDENTIALS"
CLEAR_CONFIRM="REMOVE_ISOLATED_TEST_CREDENTIALS"


def enabled():
    return allowed(frappe.local.site,frappe.get_installed_apps(),frappe.session.user,
                   frappe.conf.get("abenext_engage_provider_test"),frappe.conf.get("abenext_engage_e1_test"))


def gate():
    if not enabled():
        frappe.throw("Provider test requires explicitly enabled isolated Frappe-only Administrator site with E1 disabled",frappe.PermissionError)


def private_dir():
    path=Path(frappe.get_site_path("private"))
    if path.is_symlink() or not path.is_dir():
        raise RuntimeError("Protected site-private directory required")
    return path.resolve()


def path_for(name):
    if not valid_id(name):
        raise ValueError("Invalid connection ID")
    return private_dir()/("engage-provider-"+name+".enc")


def check_provider(name):
    if not valid_id(name):
        raise ValueError("Invalid connection ID")
    record=frappe.db.get_value(DT,name,["voice_provider","connection_type","status"],as_dict=True)
    if not record or record.get("voice_provider")!="Twilio" or record.get("connection_type")!="Voice API" or record.get("status")!="Draft":
        raise ValueError("Choose a saved Twilio Voice API draft")


def read_cipher(path):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as stream:
        st=os.fstat(stream.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_uid!=os.getuid() or st.st_mode & 0o077 or st.st_size>4096:
            raise ValueError("Unsafe credential file")
        data=stream.read(4097)
        if not data or len(data)>4096:
            raise ValueError("Invalid credential file")
        return data.decode("ascii")


def store_cipher(path,cipher):
    # Existing file must itself pass protected-file checks; replace atomically.
    try:
        read_cipher(path)
    except FileNotFoundError:
        pass
    fd,tmp=tempfile.mkstemp(prefix=".engage-credential-",dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as stream:
            stream.write(cipher.encode("ascii"));stream.flush();os.fsync(stream.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def configure(name,confirmation=None):
    """CLI only. Credentials never in arguments, browser requests, or return values."""
    gate()
    if confirmation!=CONFIG_CONFIRM or not sys.stdin.isatty():
        raise RuntimeError("Explicit confirmation and an interactive terminal required")
    check_provider(name)
    if not frappe.conf.get("encryption_key"):
        raise RuntimeError("Existing Frappe site encryption key required; configure securely before continuing")
    from frappe.utils.password import encrypt
    with attempt_lock(private_dir()):
        check_provider(name)
        with warnings.catch_warnings():
            warnings.simplefilter("error",getpass.GetPassWarning)
            sid=getpass.getpass("Twilio test account SID (hidden): ")
            token=getpass.getpass("Twilio test auth token (hidden): ")
        try:
            sid,token=validate_credentials(sid,token)
            cipher=encrypt(json.dumps({"sid":sid,"token":token},separators=(",",":")))
            store_cipher(path_for(name),cipher)
        except Exception:
            raise RuntimeError("Credential storage failed; verify format, permissions and site encryption key") from None
    return {"state":"Encrypted test credentials saved","provider_id":name,"live_calls_enabled":False}


def clear(name,confirmation=None):
    """CLI only; allows removal even when provider metadata has changed."""
    gate()
    if confirmation!=CLEAR_CONFIRM:
        raise RuntimeError("Explicit removal confirmation required")
    path=path_for(name)
    with attempt_lock(private_dir()):
        try:
            read_cipher(path)
            path.unlink()
        except FileNotFoundError:
            pass
    return {"state":"Test credential file absent","provider_id":name}


def status(name):
    gate()
    check_provider(name)
    try:
        read_cipher(path_for(name))
    except FileNotFoundError:
        return {"state":"Not configured","configured":False}
    except Exception:
        return {"state":"Credential file unavailable","configured":False}
    return {"state":"Encrypted file present; access not verified","configured":True}


def test(name,confirmation):
    gate()
    if confirmation!=CONFIRM:
        raise ValueError("Explicit account-read authorization required")
    check_provider(name)
    if not frappe.conf.get("encryption_key"):
        return {"state":"Unverified","reason":"Site encryption key unavailable"}
    from frappe.utils.password import decrypt
    with attempt_lock(private_dir()):
        try:
            data=json.loads(decrypt(read_cipher(path_for(name))))
            sid,token=validate_credentials(data["sid"],data["token"])
        except Exception:
            return {"state":"Unverified","reason":"Credentials unavailable or invalid"}
        try:
            from abenext_engage.engage_license_api import licensed_verification
            return licensed_verification("isolated-twilio-account",{"connection":name,"account":sid},lambda:account_read(sid,token),lambda r:r.get("state")=="Account access verified")
        except Exception:
            return {"state":"Unverified","reason":"Account read failed"}
