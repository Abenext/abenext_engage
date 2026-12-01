"""Site encryption bootstrap at authorized installation, not ordinary web requests."""
import json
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


def before_install():
    _initialize()


def ensure_ready(confirmation=None):
    if frappe.session.user!="Administrator" or "abenext_engage" not in frappe.get_installed_apps():
        frappe.throw("Administrator installation maintenance required",frappe.PermissionError)
    if confirmation!="AUTHORIZED_ENGAGE_INSTALL_MAINTENANCE":
        raise RuntimeError("Explicit maintenance authorization required")
    return _initialize()
