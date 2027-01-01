"""Keeps a private copy of the owner's website text for the AI. Started by the owner or, when it is
more than a day old, by the next visitor; the reading itself always runs in the background."""
import datetime as dt
import json
import os
import tempfile
import frappe
from abenext_engage import site_pages

STATE="engage-site-learn"
JOB="engage-site-learn"
_held={}


def path():
    from abenext_engage.provider_credentials import private_dir
    return private_dir()/site_pages.FILE


def index(sites):
    """The index of the saved pages, or None. Kept in memory until the file changes."""
    try:stamp=path().stat().st_mtime_ns
    except FileNotFoundError:return None
    key=frappe.local.site
    if _held.get(key,(0,))[0]!=stamp:
        data=json.loads(path().read_text(encoding="utf-8"))
        _held[key]=(stamp,data["sites"],site_pages.Index(data["pages"]))
    return _held[key][2] if sorted(_held[key][1])==sorted(sites) else None


def start(sites,force=False):
    """One reading at a time; a failed one is tried again after an hour."""
    if not sites or (not force and frappe.cache.get_value(STATE)):return False
    frappe.cache.set_value(STATE,{"state":"waiting"},expires_in_sec=3600)
    frappe.enqueue("abenext_engage.site_learn.run",queue="long",timeout=600,job_id=JOB,deduplicate=True,sites=list(sites))
    return True


def refresh(data):
    """Called when a visitor comes; costs one look at a file date."""
    try:
        if not data["learn"]:return
        try:old=dt.datetime.now().timestamp()-path().stat().st_mtime>86400 or index(data["sites"]) is None
        except FileNotFoundError:old=True
        if old:start(data["sites"])
    except Exception as exc:
        frappe.logger().warning("Engage: website reading not started: "+type(exc).__name__)


def run(sites):
    def progress(done,total):
        if done%5==0:frappe.cache.set_value(STATE,{"state":"reading","done":done,"total":total},expires_in_sec=900)
    frappe.cache.set_value(STATE,{"state":"reading","done":0,"total":0},expires_in_sec=900)
    try:pages=site_pages.crawl(sites,progress=progress)
    except Exception as exc:
        pages=[];frappe.log_error("Engage: website could not be read",type(exc).__name__)
    if not pages:
        # The earlier copy, if there is one, stays in use.
        frappe.cache.set_value(STATE,{"state":"failed"},expires_in_sec=3600);return
    target=path();handle,name=tempfile.mkstemp(dir=target.parent,prefix=".engage-pages-")
    try:
        with os.fdopen(handle,"w",encoding="utf-8") as file:json.dump({"sites":list(sites),"pages":pages},file,ensure_ascii=False)
        os.replace(name,target)
    except BaseException:
        if os.path.exists(name):os.unlink(name)
        raise
    frappe.cache.delete_value(STATE)


def status(sites):
    now=frappe.cache.get_value(STATE) or {}
    try:
        found=index(sites);at=dt.datetime.fromtimestamp(path().stat().st_mtime).strftime("%d %b %Y, %H:%M") if found else ""
    except FileNotFoundError:found=None;at=""
    return {"pages":len(found.pages) if found else 0,"at":at,"state":now.get("state") or ("ready" if found else "none"),"done":now.get("done") or 0,"total":now.get("total") or 0}
