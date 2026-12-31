"""Internal Frappe Password storage for the central HMAC signing secret.

Only the fixed settings record and field are supported. No whitelisted methods.
"""
DOCTYPE="ABX Engage Settings"
FIELD="licensing_signing_secret"

def require_password_field():
    import frappe
    field=frappe.get_meta(DOCTYPE).get_field(FIELD)
    if not field or field.fieldtype!="Password" or not field.hidden or not field.read_only:
        raise RuntimeError("Complete Engage licensing schema migration first")

def _validated(value):
    import re
    if not isinstance(value,str) or not re.fullmatch(r"[A-Za-z0-9_-]{43,128}",value):
        raise ValueError("Invalid licensing credential")
    return value

def load_secret():
    from frappe.utils.password import get_decrypted_password
    require_password_field()
    return _validated(get_decrypted_password(DOCTYPE,DOCTYPE,FIELD,raise_exception=False))

def has_secret():
    try:return bool(load_secret())
    except Exception:return False

def store_secret(secret,replace=False):
    import frappe
    from frappe.utils.password import get_decrypted_password,set_encrypted_password
    require_password_field()
    secret=_validated(secret)
    prior=get_decrypted_password(DOCTYPE,DOCTYPE,FIELD,raise_exception=False)
    if prior==secret:return
    # Replacement only follows a fresh, server-confirmed activation.
    if prior and not replace:raise PermissionError("Existing licensing credential must not be overwritten")
    set_encrypted_password(DOCTYPE,DOCTYPE,secret,FIELD)
    # The activation reply is single-use; persist before writing metadata or
    # fetching public signing keys. Called under the installation file lock.
    frappe.db.commit()
    if load_secret()!=secret:raise RuntimeError("Licensing credential persistence not confirmed")
