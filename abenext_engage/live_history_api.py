"""Administrator-only read access to existing-site live ledger. No dispatch."""
import base64
import frappe
from abenext_engage.e2_api import require_admin
from abenext_engage.provider_credentials import private_dir
from abenext_engage.live_call_ledger import Ledger
from abenext_engage.gemini_setup import protected_post

@frappe.whitelist(methods=["GET"])
def history():
    require_admin()
    ledger=Ledger(private_dir())
    if not ledger.path.exists():
        return {"rows":[]}
    return {"rows":ledger.history()}

@frappe.whitelist(methods=["POST"])
def artifact(request_id,kind,confirmation=None):
    require_admin()
    if not protected_post() or confirmation!="VIEW_PRIVATE_LIVE_ARTIFACT":
        frappe.throw("Explicit private artifact access required",frappe.PermissionError)
    try:
        data=Ledger(private_dir()).artifact(request_id,kind)
        return {"available":True,"kind":kind,"content":base64.b64encode(data).decode("ascii") if isinstance(data,bytes) else data}
    except Exception:
        return {"available":False}


def _review_gate(confirmation,expected):
    require_admin()
    if not protected_post() or confirmation!=expected:
        frappe.throw("Explicit review authorization required",frappe.PermissionError)
    flag=frappe.conf.get("abenext_engage_live_commitment_drafts")
    if type(flag) is not int or flag!=1:
        frappe.throw("AI commitment drafts are not enabled",frappe.PermissionError)

def _matched_contact(evidence,*,for_update=False):
    import hashlib
    import hmac
    from abenext_engage.live_phone_policy import valid_number
    matches=[]
    last=""
    while True:
        rows=frappe.get_all("ABX Engage Contact",
            filters={"status":"Active","mobile_number":["!=",""],"name":[">",last]},
            fields=["name","contact_name","mobile_number","modified"],order_by="name asc",limit_page_length=200)
        for row in rows:
            number=row.mobile_number
            if valid_number(number) and hmac.compare_digest(
                hashlib.sha256((evidence["digest"]+number).encode()).hexdigest(),evidence["peer_hash"]):
                matches.append(row)
                if len(matches)>1:raise ValueError("Multiple active contacts match the caller. Resolve duplicate contacts.")
        if len(rows)<200:break
        last=rows[-1].name
    if len(matches)!=1:
        raise ValueError("No unique active contact matches the caller's saved mobile number.")
    person=matches[0]
    if for_update:
        fresh=frappe.db.get_value("ABX Engage Contact",person.name,
            ["name","contact_name","mobile_number","modified","status"],as_dict=True,for_update=True)
        if not fresh or fresh.status!="Active" or fresh.mobile_number!=person.mobile_number or fresh.modified!=person.modified:
            raise ValueError("Contact changed. Review again.")
        person=fresh
    return person

def _commitment_plan(request_id,*,for_update=False):
    import datetime as dt
    import hashlib
    import json
    from abenext_engage.live_commitment_policy import task_ids,task_values
    evidence=Ledger(private_dir()).commitment_evidence(request_id)
    person=_matched_contact(evidence,for_update=for_update)
    ids=task_ids(request_id)
    item=evidence["draft"]["commitment"]
    values=task_values(item,person.name,ids,dt.datetime.now(dt.timezone.utc))
    digest=hashlib.sha256(json.dumps({"request":request_id,"draft":evidence["draft"],
        "contact":person.name,"revision":str(person.modified)},sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    return person,ids,item,values,digest

def _existing_tasks(ids):
    pairs=(("review","ABX Engage Call Review"),("commitment","ABX Engage Commitment"),("followup","ABX Engage Follow Up"))
    found=[bool(frappe.db.exists(doctype,ids[kind])) for kind,doctype in pairs]
    if any(found):
        if all(found):return True
        raise ValueError("Partial task records exist. Review before retrying.")
    return False

@frappe.whitelist(methods=["POST"])
def commitment_preview(request_id,confirmation=None):
    _review_gate(confirmation,"REVIEW_CONSENTED_AI_COMMITMENT")
    from abenext_engage.live_commitment_policy import task_ids
    try:
        ids=task_ids(request_id)
        if _existing_tasks(ids):
            return {"available":False,"reason":"Commitment and follow-up already created."}
        person,ids,item,values,digest=_commitment_plan(request_id)
        return {"available":True,"contact":person.contact_name,"draft":item,"approval_digest":digest}
    except (ValueError,TypeError,KeyError,OverflowError):
        return {"available":False,"reason":"No eligible draft: verify retained consented evidence, unique active contact and future agreed time."}

@frappe.whitelist(methods=["POST"])
def create_commitment(request_id,approval_digest,confirmation=None):
    _review_gate(confirmation,"CREATE_REVIEWED_AI_COMMITMENT_AND_FOLLOWUP")
    import hmac
    from abenext_engage.e1_policy import attempt_lock
    from abenext_engage.live_commitment_policy import task_ids
    from abenext_engage.e2_api import spec_for
    ids=task_ids(request_id)
    if not isinstance(approval_digest,str):
        raise ValueError("Exact review required")
    with attempt_lock(private_dir()):
        if _existing_tasks(ids):
            return {"created":False,"already_created":True,"external_dispatches":0}
        person,ids,item,values,digest=_commitment_plan(request_id,for_update=True)
        if not hmac.compare_digest(digest,approval_digest):
            raise ValueError("Draft or contact changed. Review again.")
        try:
            for key,kind in (("review","reviews"),("commitment","commitments"),("followup","followups")):
                spec=spec_for(kind)
                doc=frappe.get_doc({"doctype":spec["doctype"],**values[key]})
                doc.insert(ignore_permissions=True,set_name=ids[key])
                if doc.name!=ids[key]:raise RuntimeError("Task identity mismatch")
            frappe.db.commit()
        except BaseException:
            frappe.db.rollback()
            raise
        return {"created":True,"commitment":ids["commitment"],"follow_up":ids["followup"],"external_dispatches":0}
