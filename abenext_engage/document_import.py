"""CLI-only fictional document extraction into an existing Draft Knowledge source."""
import json
import os
import re
import stat
import subprocess
from pathlib import Path
import frappe
from abenext_engage.e4_api import require_schema,save_knowledge
from abenext_engage.integration_check import guard,CONFIRMATION
from abenext_engage.document_policy import MAX_FILE,clean_text


def import_draft(filename,title,language="English",confirmation=None):
    require_schema()
    guard(frappe.local.site,frappe.get_installed_apps(),frappe.session.user,
          frappe.conf.get("abenext_engage_e1_test"),confirmation)
    if not isinstance(filename,str) or not re.fullmatch(r"TEST-[A-Za-z0-9_.-]{1,100}\.(?:txt|pdf|docx)",filename):
        raise ValueError("Use a fictional TEST- filename")
    private=Path(frappe.get_site_path("private"))
    folder=private/"engage-document-import"
    if private.is_symlink() or folder.is_symlink() or not folder.is_dir():
        raise ValueError("Protected import directory required")
    info=folder.stat()
    if info.st_uid!=os.getuid() or info.st_mode&0o077:
        raise ValueError("Import directory must be private (0700)")
    fd=os.open(folder/filename,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as stream:
        info=os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode&0o077 or not 0<info.st_size<=MAX_FILE:
            raise ValueError("Protected file required (0600, maximum 2 MiB)")
        raw=stream.read(MAX_FILE+1)
    python=private/"engage-e1-venv/bin/python"
    script=Path(frappe.get_app_path("abenext_engage")).parent/"media/document_extract.py"
    try:
        result=subprocess.run([str(python.resolve()),str(script.resolve()),Path(filename).suffix],input=raw,
                              stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=12,check=True)
        parsed=json.loads(result.stdout)
        if parsed.get("ok") is not True:
            raise ValueError("Extraction rejected")
        content=clean_text(parsed["content"])
    except Exception:
        raise RuntimeError("Extraction unavailable; verify file, parser and bounds") from None
    saved=save_knowledge({"title":title,"source_type":"Document Text","language":language,
                         "content":content,"status":"Draft"})
    return {"draft":saved["name"],"characters":len(content),"status":"Draft","review_required":True}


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
