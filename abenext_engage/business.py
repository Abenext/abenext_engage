"""The owner's description of the business, used by the chat, website calls and phone calls."""
import frappe
from abenext_engage import business_policy as rules
from abenext_engage import meetings,site_learn


def load():
    value=frappe.conf.get(rules.SETTING)
    data=rules.saved(value)
    if not (isinstance(value,dict) and "learn" in value):
        # Until this page is saved, the earlier choice in the website chat counts.
        old=frappe.conf.get("abenext_engage_site_chat")
        if isinstance(old,dict) and old.get("learn") is False:data["learn"]=False
    return data


def websites(data=None):
    """The websites that the AI reads: the ones written here, otherwise those of the website chat."""
    data=data or load()
    if data["websites"]:return data["websites"]
    from abenext_engage.site_chat import settings
    return settings()["sites"]


def for_calls():
    """For phone calls: the owner's words and a short overview of the website."""
    data=load();text=rules.card(data)
    try:pages=site_learn.index(websites(data)) if data["learn"] else None
    except Exception:pages=None
    if pages:text+="\n\nThe company's website in short:\n"+pages.overview(7000)
    return text.strip()


def public(data):
    from abenext_engage.e6_api import company_name,get_settings
    sites=websites(data)
    hint=""
    if not sites:
        from abenext_engage.site_chat_policy import host
        try:hint=host(get_settings().get("company_website"))
        except Exception:pass
    return {**data,"websites":sites or ([hint] if hint else []),"company":company_name(),"filled":rules.filled(data),
            "meetings_ready":meetings.available(),"meeting_problem":frappe.cache.get_value(meetings.TROUBLE) or "","website":site_learn.status(sites),"limits_of":{k:v[0] for k,v in rules.FIELDS.items()}}


@frappe.whitelist(methods=["GET"])
def details():
    from abenext_engage.agent_api import require_admin
    require_admin()
    return public(load())


def _owner():
    from abenext_engage.agent_api import require_admin
    from abenext_engage.engage_license_api import require_writable
    from abenext_engage.gemini_setup import protected_post
    require_admin()
    if not protected_post():frappe.throw("Protected request required",frappe.PermissionError)
    require_writable()


@frappe.whitelist(methods=["POST"])
def save(values):
    _owner()
    from abenext_engage.e1_policy import attempt_lock
    from abenext_engage.provider_credentials import private_dir
    from frappe.installer import update_site_config
    try:new=rules.validate(values)
    except ValueError as exc:return {"saved":False,"reason":str(exc)}
    with attempt_lock(private_dir()):
        old=load()
        if new!=old:update_site_config(rules.SETTING,new)
    sites=websites(new)
    if new["learn"] and sites and not site_learn.status(sites)["pages"]:site_learn.start(sites)
    return {"saved":True,**public(new)}


@frappe.whitelist(methods=["POST"])
def read_again():
    """The owner's button: the whole website is read again in the background."""
    _owner()
    data=load();sites=websites(data)
    if not data["learn"] or not sites:return {"started":False,"reason":"Write your website, tick the box and press Save first."}
    return {"started":site_learn.start(sites,force=True),"website":site_learn.status(sites)}


@frappe.whitelist(methods=["POST"])
def draft(websites):
    """Reads the website and returns a draft. Nothing is saved: the owner checks it first."""
    _owner()
    import uuid
    from abenext_engage import gemini_setup,site_pages
    from abenext_engage.engage_license_api import licensed_provider_call
    from abenext_engage.gemini_chat import write
    from abenext_engage.site_chat_policy import host
    try:sites=list(dict.fromkeys(filter(None,(host(x) for x in websites)))) if isinstance(websites,list) and len(websites)<=5 else []
    except ValueError as exc:return {"ready":False,"reason":str(exc)}
    if not sites:return {"ready":False,"reason":"Write your website first."}
    pages=site_learn.index(sites)
    if pages is None:
        # A quick look now; the whole website is read in the background after saving.
        try:found=site_pages.crawl(sites,pause=0,seconds=25)
        except Exception:found=[]
        if not found:return {"ready":False,"reason":"This website could not be read. Check the address, or fill in the boxes yourself."}
        pages=site_pages.Index(found)
    text=pages.overview(20000)+"\n\nPassages:\n"+"\n".join(r["page"]+" - "+r["heading"]+": "+r["text"] for q in ("price pricing plans packages cost","services products features","address phone email working hours contact","frequently asked questions delivery payment refund policy")
                                                         for r in pages.find(q,characters=5000))
    try:
        result=licensed_provider_call("engage.chat_preview",["business-draft",str(uuid.uuid4())],"business",{"sites":sites},
            lambda:write(gemini_setup.load(),rules.DRAFT,text[:45000]),confirmed=lambda r:r.get("verified") is True)
        return {"ready":True,"draft":rules.drafted(result["answer"]),"pages":len(pages.pages)}
    except Exception as exc:
        frappe.clear_messages()
        from abenext_engage.site_chat import told
        frappe.log_error("Engage: business draft not written",type(exc).__name__)
        try:reason=told(exc)
        except Exception:reason=""
        return {"ready":False,"reason":"The draft could not be written. "+(reason or "Try again, or fill in the boxes yourself.")}
