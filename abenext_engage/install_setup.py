"""Site encryption bootstrap at authorized installation, not ordinary web requests."""
import json
import subprocess
import sys
from importlib.metadata import version, PackageNotFoundError
from pathlib import Path
import frappe
from abenext_engage.e1_policy import attempt_lock
from abenext_engage.install_policy import decision


def _key_is_valid(key):
    if not key:
        return False
    try:
        from cryptography.fernet import Fernet
        Fernet(key.encode("ascii") if isinstance(key,str) else key)
        return True
    except Exception:
        return False


def status():
    key=frappe.conf.get("encryption_key")
    return {"encryption_key_present":bool(key),"encryption_key_format_valid":_key_is_valid(key)}


def _read_config(path):
    if path.is_symlink() or not path.is_file():
        raise RuntimeError("Expected regular site configuration file")
    config=json.loads(path.read_text())
    if not isinstance(config,dict):
        raise RuntimeError("Invalid site configuration")
    return config


def _initialize():
    from abenext_engage.provider_credentials import private_dir
    from frappe.utils.password import get_encryption_key
    private=private_dir()
    config_path=Path(frappe.get_site_path("site_config.json"))
    # Other application writes must be quiescent during installation.
    with attempt_lock(private):
        disk=_read_config(config_path)
        current=frappe.conf.get("encryption_key")
        if "encryption_key" in disk:
            actual=disk["encryption_key"]
            if not _key_is_valid(actual) or (current and current!=actual):
                raise RuntimeError("Existing key invalid or inconsistent; restore original configuration")
            frappe.conf.encryption_key=actual
            return {"state":"preserved",**status()}
        if current:
            if not _key_is_valid(current):
                raise RuntimeError("Existing effective key invalid; restore original configuration")
            return {"state":"preserved",**status()}
        if "encryption_key" in frappe.conf:
            raise RuntimeError("Empty encryption key setting; administrator recovery required")
        rows=frappe.db.multisql({"mariadb":"SELECT COUNT(*) FROM `__Auth` WHERE encrypted = 1",
                                "postgres":'SELECT COUNT(*) FROM "__Auth" WHERE encrypted = 1'})
        count=int(rows[0][0])
        protected=any(private.glob("engage-*.enc"))
        if decision(current,"encryption_key" in disk,count,protected)!="initialize":
            raise RuntimeError("Missing key with encrypted data; restore original key, never generate a replacement")
        if "encryption_key" in _read_config(config_path):
            raise RuntimeError("Site configuration changed; rerun maintenance checks")
        key=get_encryption_key()
        persisted=_read_config(config_path).get("encryption_key")
        if not _key_is_valid(key) or persisted!=key:
            raise RuntimeError("Site encryption key persistence could not be verified")
        return {"state":"initialized",**status()}


def _initialize_licence():
    from abenext_engage.engage_license_api import initialize_v2
    return initialize_v2()


def before_install():
    # Frappe invokes this before registering the app and syncing its schema.
    if frappe.session.user!="Administrator" or getattr(frappe.local,"request",None):
        raise RuntimeError("Administrator CLI installation required")
    _initialize()
    _initialize_licence()
    _provision_runtime()
    from abenext_engage.provider_credentials import private_dir
    from abenext_engage.live_artifact_crypto import initialize
    private=private_dir()
    with attempt_lock(private):
        initialize(private)
    print("Abenext Engage: private runtime and artifact encryption ready; live dispatch remains disabled.")
    # Best-effort preparation cannot break unrelated site installation.
    if str(frappe.local.site).lower()!="abenext.com":
        try:
            _prepare_media()
        except Exception as exc:
            print("Abenext Engage: media plan requires administrator attention ("+type(exc).__name__+").")


def _prepare_media():
    """CLI only. Generate a per-site deployment plan; never start a process."""
    import os
    import fcntl
    import importlib.util
    from abenext_engage.provider_credentials import private_dir
    from abenext_engage.live_runtime_policy import port
    from abenext_engage.live_runtime_api import local_health
    from abenext_engage.live_call_ledger import Ledger
    from frappe.installer import update_site_config
    if frappe.session.user!="Administrator" or getattr(frappe.local,"request",None):
        raise PermissionError("Administrator CLI preparation required")
    site=str(frappe.local.site)
    if site.lower()=="abenext.com":return {"state":"owner_site_preserved"}
    private=private_dir()
    bench=private.parents[2]
    script=Path(frappe.get_app_path("abenext_engage")).parent/"release/live_service_plan.py"
    spec=importlib.util.spec_from_file_location("engage_media_plan",script)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    lock=bench/"sites/.abenext-engage-media-plan.lock"
    with os.fdopen(os.open(lock,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600),"a") as guard:
        fcntl.flock(guard,fcntl.LOCK_EX)
        if frappe.conf.get("abenext_engage_live_runtime_enabled") or local_health()["service_reachable"] or Ledger(private).active_calls():
            return {"state":"existing_runtime_preserved"}
        configured=frappe.conf.get("abenext_engage_live_media_port")
        if isinstance(configured,str) and configured.isdecimal():configured=int(configured)
        listen=module.available_port(bench,site) if configured is None else port(configured)
        result=module.prepare(bench,site,listen)
        if configured is None:
            update_site_config("abenext_engage_live_media_port",listen)
        return result


def prepare_media(confirmation=None):
    if confirmation!="AUTHORIZED_ENGAGE_INSTALL_MAINTENANCE" or "abenext_engage" not in frappe.get_installed_apps():
        raise PermissionError("Explicit installed-site maintenance required")
    return _prepare_media()


def media_plan_status():
    """Non-secret local summary, not a health or authorization claim."""
    from abenext_engage.provider_credentials import private_dir
    try:
        path=private_dir()/"engage-media-plan.json"
        if path.is_symlink() or path.stat().st_size>2048:return False
        data=json.loads(path.read_text())
        return data.get("prepared") is True and data.get("site")==str(frappe.local.site) and data.get("port")==int(frappe.conf.get("abenext_engage_live_media_port") or 0)
    except (OSError,ValueError,TypeError,AttributeError):return False


def ensure_ready(confirmation=None):
    if frappe.session.user!="Administrator" or "abenext_engage" not in frappe.get_installed_apps():
        frappe.throw("Administrator installation maintenance required",frappe.PermissionError)
    if confirmation!="AUTHORIZED_ENGAGE_INSTALL_MAINTENANCE":
        raise RuntimeError("Explicit maintenance authorization required")
    result=_initialize()
    _initialize_licence()
    return result


def runtime_health():
    """Local checks only, never contact an AI provider."""
    from abenext_engage import __version__
    from abenext_engage.provider_credentials import private_dir
    python=private_dir()/"engage-e1-venv/bin/python"
    try:
        metadata=version("abenext_engage")
    except PackageNotFoundError:
        metadata="missing"
    result={"version":__version__,"package_version":metadata,"version_match":metadata==__version__,"runtime_present":python.is_file(),"dependencies_ready":False}
    if result["runtime_present"]:
        try:
            check=subprocess.run([str(python),"-c","import starlette,uvicorn,websockets,twilio,pypdf,openpyxl,defusedxml; assert websockets.__version__ == '15.0.1'"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=8)
            result["dependencies_ready"]=check.returncode==0
        except (OSError,subprocess.SubprocessError):
            pass
    result["ready"]=result["version_match"] and result["runtime_present"] and result["dependencies_ready"]
    return result

def ensure_runtime(confirmation=None):
    """Explicit operator maintenance; no package installation from web requests."""
    if frappe.session.user!="Administrator" or "abenext_engage" not in frappe.get_installed_apps():
        frappe.throw("Administrator installation maintenance required",frappe.PermissionError)
    if confirmation!="AUTHORIZED_ENGAGE_INSTALL_MAINTENANCE":
        raise RuntimeError("Explicit maintenance authorization required")
    if getattr(frappe.local,"request",None):
        raise RuntimeError("Administrator CLI maintenance required")
    _provision_runtime()
    result=runtime_health()
    if not result["ready"]:
        raise RuntimeError("Private runtime verification failed")
    return result


def _provision_runtime():
    """Shared fresh-install/maintenance path, never callable from a web request."""
    if frappe.session.user!="Administrator" or getattr(frappe.local,"request",None):
        raise RuntimeError("Administrator CLI provisioning required")
    from abenext_engage.provider_credentials import private_dir
    private=private_dir()
    venv=private/"engage-e1-venv"
    requirements=Path(frappe.get_app_path("abenext_engage")).parent/"media/requirements.txt"
    if venv.is_symlink() or not requirements.is_file():
        raise RuntimeError("Unsafe runtime or missing requirements")
    python=venv/"bin/python"
    verify=("import importlib.metadata as m,sys; from pathlib import Path; "
            "pairs=[line.strip().split('==') for line in Path(sys.argv[1]).read_text().splitlines() if line.strip()]; "
            "assert all(m.version(n)==v for n,v in pairs); "
            "import starlette,uvicorn,websockets,twilio,cryptography,pypdf,openpyxl,defusedxml")
    with attempt_lock(private):
        if not python.is_file():
            subprocess.run([sys.executable,"-m","venv",str(venv)],check=True,timeout=180)
        probe=subprocess.run([str(python),"-c",verify,str(requirements)],
                             stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=60)
        if probe.returncode:
            subprocess.run([str(python),"-m","pip","install","-r",str(requirements)],check=True,timeout=900)
        subprocess.run([str(python),"-m","pip","check"],check=True,timeout=60)
        subprocess.run([str(python),"-c",verify,str(requirements)],check=True,timeout=60)



PREVIEW_FLAGS=("abenext_engage_twilio_setup","abenext_engage_gemini_setup","abenext_engage_site_voice_preview",
               "abenext_engage_ai_profiles","abenext_engage_site_chat_preview","abenext_engage_parallel_chat_preview")


def preview_status():
    return all(type(frappe.conf.get(flag)) is int and frappe.conf.get(flag)==1 for flag in PREVIEW_FLAGS)


def enable_client_preview(confirmation=None):
    """Explicit operator-only preview setup; does not enable telephony or send data."""
    if frappe.session.user!="Administrator" or "abenext_engage" not in frappe.get_installed_apps() or confirmation!="AUTHORIZED_ENGAGE_CLIENT_PREVIEW":
        raise RuntimeError("Explicit client preview setup authorization required")
    if not status()["encryption_key_format_valid"]:
        raise RuntimeError("Valid site encryption required")
    # Enable only local configuration and consent-based previews; no automatic external requests.
    from frappe.installer import update_site_config
    from abenext_engage.provider_credentials import private_dir
    with attempt_lock(private_dir()):
        for flag in PREVIEW_FLAGS:
            update_site_config(flag,1)
    return {"preview_configured":True,"live_calls_enabled":False}
