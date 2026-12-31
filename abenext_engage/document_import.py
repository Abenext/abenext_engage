"""Text extraction from an uploaded document into a draft Knowledge source."""
import json
import subprocess
from pathlib import Path
import frappe
from abenext_engage.e4_api import require_schema
from abenext_engage.document_policy import MAX_FILE,clean_text


@frappe.whitelist(methods=["POST"])
def preview_extract(filename,encoded,confirmation=None):
    """Parse a bounded document into reviewable form text; no storage or provider request."""
    require_schema()
    from abenext_engage.gemini_setup import protected_post
    from abenext_engage.common_voice_api import runtime
    import base64
    if not protected_post() or confirmation!="EXTRACT_KNOWLEDGE_DRAFT":
        frappe.throw("Protected document extraction required",frappe.PermissionError)
    if not isinstance(filename,str) or len(filename)>255:
        frappe.throw("Invalid filename")
    kind=Path(filename).suffix.lower()
    if kind not in (".txt",".pdf",".docx",".xlsx"):
        frappe.throw("Supported formats: TXT, PDF, DOCX, XLSX")
    if not isinstance(encoded,str) or len(encoded)>4*((MAX_FILE+2)//3):
        frappe.throw("Maximum document size is 2 MiB")
    try:
        raw=base64.b64decode(encoded,validate=True)
        if not 0<len(raw)<=MAX_FILE:raise ValueError("File bounds")
        from abenext_engage.e1_policy import attempt_lock
        from abenext_engage.provider_credentials import private_dir
        script=Path(frappe.get_app_path("abenext_engage")).parent/"media/document_extract.py"
        with attempt_lock(private_dir()):
            result=subprocess.run([str(runtime()),str(script),kind],input=raw,
                                  stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=12,check=True)
        parsed=json.loads(result.stdout)
        if parsed.get("ok") is not True:raise ValueError("Extraction rejected")
        return {"extracted":True,"content":clean_text(parsed["content"]),"review_required":True}
    except Exception:
        return {"extracted":False,"reason":"Extraction failed. Check runtime, text content and document limits; split large files."}
