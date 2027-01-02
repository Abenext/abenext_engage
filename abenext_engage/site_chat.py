"""Website chat and website calls. Eight guest calls (hello, join, send, talk, look, meet, heard, leave) and the owner's settings.

A visitor can do four things only: write to the AI, talk to it, leave a name and number, and ask for a meeting. The owner's list of
websites, limits per visitor, address and day, and two requests at a time protect the AI budget
and the other sites on the server. Nothing is written before those checks.
"""
import datetime as dt
import hashlib
import hmac
import json
import re
from contextlib import contextmanager
import frappe
from abenext_engage import site_chat_policy as rules
from abenext_engage import business_policy as business_rules
from abenext_engage import business,meetings,site_learn
from abenext_engage.agent_policy import valid_id

CONV="ABX Engage Conversation"
KNOW="ABX Engage Knowledge"
CHAT="Website chat"
CALL="Website call"


def settings():
    value=frappe.conf.get(rules.SETTING)
    return {**rules.DEFAULT,**value} if isinstance(value,dict) else dict(rules.DEFAULT)


# ---------------------------------------------------------------- guest side
def cors(response=None,request=None):
    """after_request hook: only a call that passed enter() has an origin to answer."""
    origin=getattr(frappe.local,"engage_chat_origin",None)
    if response is not None and origin and not frappe.conf.get("allow_cors"):
        response.headers["Access-Control-Allow-Origin"]=origin
        response.headers["Vary"]="Origin"


def enter(key):
    """The site's own widget key, on a website that the owner listed."""
    data=settings()
    if not (data["on"] is True or data["voice"] is True) or not isinstance(key,str) or not data["key"] or not hmac.compare_digest(key.encode(),data["key"].encode()):
        frappe.throw("Chat is not available",frappe.PermissionError)
    if frappe.session.user!="Guest" and frappe.request.method=="POST":
        frappe.throw("Chat is for visitors",frappe.PermissionError)
    own=str(frappe.local.site)
    origin=frappe.get_request_header("Origin")
    if not origin and frappe.request.method=="GET" and frappe.get_request_header("Sec-Fetch-Site")=="same-origin":origin="https://"+own
    if not rules.allowed(origin,data["sites"],own):
        frappe.throw("This website is not allowed to use the chat",frappe.PermissionError)
    frappe.local.engage_chat_origin=origin
    return data


def body(*names,most=4096,optional=()):
    """A small JSON text; text/plain needs no preflight, which Frappe does not answer."""
    request=frappe.request
    if (request.content_length or 0)>most:frappe.throw("Too long",frappe.PermissionError)
    try:data=json.loads(request.get_data(as_text=True))
    except ValueError:data=None
    if not isinstance(data,dict) or not set(names)<=set(data)<=set(names)|set(optional) or any(not isinstance(v,(str,bool)) for k,v in data.items() if k!="lines"):
        frappe.throw("Invalid message",frappe.PermissionError)
    return data


def count(name,seconds):
    """How often this happened in the current window."""
    key=frappe.cache.make_key("engage-site-chat:"+name)
    value=frappe.cache.incr(key)
    if value==1:frappe.cache.expire(key,seconds)
    return value


def address():
    return hashlib.sha256(str(frappe.local.request_ip or "").encode()).hexdigest()[:24]


@contextmanager
def as_owner():
    """Only for the fixed steps below; the visitor chooses no record, model or key."""
    frappe.set_user("Administrator")
    try:yield
    finally:frappe.set_user("Guest")


def problem(exc):
    """For the Error Log: the kind and place of an error, without messages or variables."""
    import traceback
    last=traceback.extract_tb(exc.__traceback__)[-1]
    return type(exc).__name__+" "+str(getattr(exc,"code",""))+" at "+last.filename.rsplit("/",1)[-1]+":"+str(last.lineno)


def told(exc):
    """The same error for the owner, in words that say what to do."""
    import urllib.error
    place=problem(exc)
    if isinstance(exc,urllib.error.HTTPError):
        google="googleapis.com" in str(exc.url or "")
        try:said=str(json.loads(exc.read(20000))["error"]["message"])[:220] if google else ""
        except Exception:said=""
        if not google:return "The licence server answered with error "+str(exc.code)+". Press Check License in Licensing."
        return {400:"Google did not accept the request or the API key.",401:"Google did not accept the API key.",403:"Google refused this API key or its project.",404:"Google does not offer the AI model to this account.",
                429:"The Gemini account is out of its limit or balance. Check billing in Google AI Studio."}.get(exc.code,"Google could not answer (error "+str(exc.code)+").")+(" Google says: "+said if said else "")
    if isinstance(exc,PermissionError) and "licen" in place:return "The Engage licence did not allow it: "+str(exc)[:160]+"."
    if isinstance(exc,(TimeoutError,urllib.error.URLError)):
        import traceback
        licence=any("engage_license_client" in f.filename for f in traceback.extract_tb(exc.__traceback__))
        return "No connection in time to "+("the licence server." if licence else "Google.")
    return "An error in Engage: "+place


def note(what,exc):
    """For the Error Log, and for the owner in the Website Live Chat form."""
    place=problem(exc)
    try:frappe.cache.set_value("engage-site-problem",{"what":what,"text":told(exc),"at":frappe.utils.now_datetime().strftime("%d %b, %H:%M")},expires_in_sec=7*86400)
    except Exception:pass
    frappe.log_error("Engage: website "+what,place)


def identity(*parts):
    secret=hashlib.sha256(("engage-site-chat:"+str(frappe.conf.get("encryption_key"))).encode()).digest()
    return hmac.new(secret,json.dumps(parts).encode(),hashlib.sha256).hexdigest()[:32]


def channel():
    from abenext_engage.chat_channel_api import load
    return load("website")[0]


def agent_of(data):
    from abenext_engage.agent_api import DT
    row=frappe.db.get_value(DT,data["agent"],["name","agent_name","language","status","ai_provider"],as_dict=True)
    if not row or row.status!="Draft" or row.ai_provider!="Google Gemini":raise ValueError("Agent unavailable")
    return row


def widget_version():
    with open(frappe.get_app_path("abenext_engage","public","chat.js"),"rb") as file:return hashlib.sha256(file.read()).hexdigest()[:12]


@frappe.whitelist(allow_guest=True,methods=["GET"])
def hello(key=None):
    data=enter(key)
    agent=agent_of(channel())
    site_learn.refresh(business.load()["learn"],business.websites())
    from abenext_engage.e6_api import company_name
    return {"title":data["title"] or company_name() or agent.agent_name,"welcome":data["welcome"],"color":data["color"],"lead":data["lead"] and not data["ask"],"ask":data["ask"],"urdu":data["urdu"],"language":agent.language if data["urdu"] else "English","chat":data["on"],"voice":data["voice"],"ball_style":data["ball_style"],"ball_colors":data["ball_colors"],"version":widget_version()}


def known(visitor):
    """The name that this visitor gave before the chat or call, for a day."""
    return frappe.cache.get_value("engage-site-known:"+identity("visitor",visitor)) or ""


def save_contact(visitor,person,number,address_=""):
    """A new number becomes a contact. What the owner wrote himself is never changed."""
    contact="ABX Engage Contact"
    zone=str(frappe.db.get_single_value("System Settings","time_zone") or "UTC")
    mail=frappe.db.has_column(contact,"email_id")
    old=frappe.db.get_value(contact,{"mobile_number":number},["name","reference",*(["email_id"] if mail else [])],as_dict=True)
    if old:
        if mail and address_ and not old.email_id and str(old.reference).startswith("WEB-"):
            frappe.db.set_value(contact,old.name,"email_id",address_)
        name=old.name
    else:
        from abenext_engage.calling_hours import zone_for
        doc=frappe.get_doc({"doctype":contact,"contact_name":person,"company_name":"Website chat","mobile_number":number,"email_id":address_,
            "reference":"WEB-"+identity("visitor",visitor)[:12]+"-"+identity("number",number)[:6],"timezone":zone_for(number,zone),"status":"Active"})
        # The name comes from the number: two visits in the same second still give one contact.
        fixed=identity("contact",number)
        if frappe.db.exists(contact,fixed):name=doc.insert(ignore_permissions=True).name
        else:
            name=fixed
            try:doc.insert(ignore_permissions=True,set_name=fixed)
            except frappe.DuplicateEntryError:frappe.clear_messages()
    frappe.db.commit()
    meetings.remember(identity("visitor",visitor),name,address_)


@frappe.whitelist(allow_guest=True,methods=["POST"])
def join():
    """Full name, email and mobile number, before the first message or call."""
    asked=body("key","visitor","name","email","phone")
    data=enter(asked["key"])
    if data["ask"] is not True or not re.fullmatch(r"[0-9a-f]{32}",str(asked["visitor"])):frappe.throw("Not available",frappe.PermissionError)
    wrong={}
    person=number=mail=""
    for field,check in (("name",lambda v:rules.text(v,60,"The name").replace("\n"," ")),("email",rules.email),
                        ("phone",lambda v:rules.phone(v,str(frappe.db.get_single_value("System Settings","time_zone") or "UTC")))):
        try:value=check(asked[field])
        except ValueError as exc:wrong[field]=str(exc);continue
        if field=="name":person=value
        elif field=="email":mail=value
        else:number=value
    if "name" not in wrong and not re.search(r"[^\W\d_]{2}",person):wrong["name"]="Write your full name."
    if wrong:return {"wrong":wrong}
    if count("join:"+address(),3600)>15 or count("join-day:"+frappe.utils.nowdate(),86400)>1000:return {"message":"Please try again later."}
    with as_owner():
        try:save_contact(asked["visitor"],person,number,mail)
        except Exception as exc:
            frappe.db.rollback();frappe.clear_messages()
            note("contact not saved",exc);frappe.db.commit()
            return {"message":"This could not be saved. Please try again later."}
    frappe.cache.set_value("engage-site-known:"+identity("visitor",asked["visitor"]),person,expires_in_sec=86400)
    return {"saved":True}


@frappe.whitelist(allow_guest=True,methods=["POST"])
def send():
    # The key is read first, so that a stranger's body is never parsed for a site without a chat.
    asked=body("key","visitor","id","text",optional=("language",))
    chosen=asked.get("language") if asked.get("language") in rules.CALL_LANGUAGES else ""
    data=enter(asked["key"])
    if data["on"] is not True or not re.fullmatch(r"[0-9a-f]{32}",str(asked["visitor"])) or not re.fullmatch(r"[0-9a-f]{32}",str(asked["id"])):
        frappe.throw("Invalid message",frappe.PermissionError)
    try:question=rules.text(asked["text"],rules.QUESTION,"The message")
    except ValueError as exc:return {"message":str(exc)}
    if not question:return {"message":"Write a message first."}
    person=known(asked["visitor"]) if data["ask"] else ""
    if data["ask"] and not person:return {"who":True}
    if count("address:"+address(),3600)>rules.PER_ADDRESS:return {"message":rules.fallback("",data["lead"]),"stop":True}
    from abenext_engage.channel_budget import private_lock
    from abenext_engage.provider_credentials import private_dir
    label=("WEB-"+identity("visitor",asked["visitor"])+" "+person).strip()
    name=identity("message",asked["visitor"],asked["id"])
    language=""
    with as_owner():
        try:
            agent=agent_of(channel());language=(chosen or agent.language) if data["urdu"] else "Urdu" if rules.urdu(question) else "English";agent.language=language
            earlier=frappe.db.get_value(CONV,name,["session_label","question","answer"],as_dict=True)
            if earlier:return {"answer":earlier.answer} if (earlier.session_label,earlier.question)==(label,question) else {"message":rules.fallback(language,data["lead"])}
            turns=frappe.db.count(CONV,{"session_label":label,"source_title":CHAT})
            today=messages_today()
            if turns>=rules.TURNS or max(today,count("day:"+frappe.utils.nowdate(),86400)-1)>=data["daily"]:
                return {"message":rules.fallback(language,data["lead"]),"stop":True}
            for number in range(2):
                try:
                    with private_lock(private_dir(),"engage-site-chat-%d.lock"%number):
                        return answer(agent,data,label,name,question,turns,person,identity("visitor",asked["visitor"]))
                except BlockingIOError:continue
            return {"busy":True}
        except Exception as exc:
            frappe.db.rollback();frappe.clear_messages()
            note("chat answer failed",exc)
            frappe.db.commit()
            return {"message":rules.fallback(language,data["lead"])}


def messages_today():
    return frappe.db.count(CONV,{"session_label":["like","WEB-%"],"source_title":CHAT,"creation":[">=",frappe.utils.nowdate()]})


def knowledge(ids,language):
    from abenext_engage.e4_policy import KNOWLEDGE_FIELDS,live_context
    rows=frappe.get_all(KNOW,filters={"name":["in",ids],"status":["in",["Ready","Ready for Preview"]]},fields=["name",*KNOWLEDGE_FIELDS],order_by="name asc") if ids else []
    return live_context([{k:r[k] for k in KNOWLEDGE_FIELDS} for r in rows],language)


def here():
    """Today and now where the company is: the AI works out "tomorrow" from it."""
    from zoneinfo import ZoneInfo
    return dt.datetime.now(ZoneInfo(meetings.zone()))


def arrange(args,profile,visitor,turn,voice=False):
    """A problem with a meeting must not cost the visitor the answer."""
    try:return meetings.request(visitor,address(),turn,profile,args,voice)
    except Exception as exc:
        frappe.db.rollback();frappe.clear_messages()
        frappe.log_error("Engage: meeting request failed",problem(exc));frappe.db.commit()
        return {"result":"not possible now","note":"Nothing was saved. Say that the team will get in touch."}


def answer(agent,data,label,name,question,turns,person="",visitor=""):
    from abenext_engage import gemini_setup
    from abenext_engage.chat_test_policy import MODE
    from abenext_engage.e6_api import company_name
    from abenext_engage.engage_license_api import licensed_provider_call
    from abenext_engage.gemini_chat import ask
    from abenext_engage.usage_policy import token_pair
    source=channel()["source"];profile=business.load();meets=meetings.offered(profile)
    pages=site_learn.index(business.websites(profile)) if profile["learn"] else None
    system=rules.instructions(company_name(),agent.language,str(frappe.db.get_value("ABX Engage Agent",agent.name,"instructions") or "")[:4000],
                              knowledge(data["sources"] or ([] if pages or not source else [source]),"English + Urdu"),data["lead"] and not data["ask"],pages.overview(8000) if pages else "",person,not data["urdu"],business_rules.card(profile),profile["web"],here(),meets)
    past=frappe.get_all(CONV,filters={"session_label":label,"source_title":CHAT},fields=["question","answer"],order_by="turn_number desc",limit_page_length=rules.MEMORY)[::-1]
    talk=[x for row in past for x in (("user",row.question),("model",row.answer))]+[("user",question)]
    result=licensed_provider_call("engage.chat_preview",["site-chat",name],agent.name,{"question":question,"turn":turns+1},
        lambda:ask(gemini_setup.load(),system,talk,search=pages.find if pages else None,web=profile["web"],quality=data["quality"],meet=(lambda args:arrange(args,profile,visitor,name)) if meets else None),confirmed=lambda r:r.get("verified") is True)
    reply=rules.plain(result["answer"])[:2000]
    title=source and frappe.db.get_value(KNOW,source,["title","modified"],as_dict=True)
    doc=frappe.get_doc({"doctype":CONV,"session_label":label,"language":agent.language,"question":question,"answer":reply,"match_status":"AI assisted",
        "knowledge_source":source if title else "","source_title":CHAT,"source_modified":str(title.modified) if title else "","mode":MODE,"ai_model":result["model"],
        "turn_number":turns+1,"usage_json":json.dumps(token_pair(result["usage"]))})
    doc.flags.engage_ai_exchange=True
    doc.insert(ignore_permissions=True,set_name=name)
    frappe.db.commit()
    forget("chat answer failed")
    return {"answer":reply,"looked":result.get("looked") or []}


def forget(what):
    """It works again, so the old problem is no longer shown."""
    old=frappe.cache.get_value("engage-site-problem")
    if old and old.get("what")==what:frappe.cache.delete_value("engage-site-problem")


def calls_today():
    return int(frappe.cache.get(frappe.cache.make_key("engage-site-chat:calls:"+frappe.utils.nowdate())) or 0)


@frappe.whitelist(allow_guest=True,methods=["POST"])
def talk():
    """One voice call: a token that opens one Gemini session with our own setup, for a few minutes.
    The sound goes between the visitor's browser and Google; the Gemini key never leaves this server."""
    asked=body("key","visitor","id","language","agree",optional=("attempt",));asked.setdefault("attempt","0") # older copies of chat.js
    data=enter(asked["key"])
    if (data["voice"] is not True or asked["agree"] is not True or asked["language"] not in rules.CALL_LANGUAGES or asked["attempt"] not in ("0","1","2","3")
            or not re.fullmatch(r"[0-9a-f]{32}",str(asked["visitor"])) or not re.fullmatch(r"[0-9a-f]{32}",str(asked["id"]))):
        frappe.throw("Not available",frappe.PermissionError)
    person=known(asked["visitor"]) if data["ask"] else ""
    if data["ask"] and not person:return {"who":True}
    call=identity("call",asked["visitor"],asked["id"])
    attempt=int(asked["attempt"])
    # A second or third attempt belongs to a call that is already counted, and is used once.
    if attempt:
        if not frappe.cache.get_value("engage-site-call:"+call) or count("again:"+call+asked["attempt"],900)>1:return {"failed":True}
    elif count("call:"+address(),3600)>rules.CALLS_PER_ADDRESS or count("calls:"+frappe.utils.nowdate(),86400)>data["voice_daily"]:return {"full":True}
    with as_owner():
        try:
            from abenext_engage import gemini_setup
            from abenext_engage.e6_api import company_name
            from abenext_engage.engage_license_api import licensed_provider_call
            from abenext_engage.gemini_site_call import choices,prepare,ticket
            from abenext_engage.live_phone_api import selected
            from abenext_engage.spoken_urdu import gender
            saved=channel()
            agent=agent_of(saved)
            doc,profile=selected(agent.name);own=business.load();meets=meetings.offered(own)
            language=asked["language"] if data["urdu"] else "English"
            pages=site_learn.index(business.websites(own)) if own["learn"] else None
            earlier=[(r.question,r.answer) for r in frappe.get_all(CONV,filters={"session_label":("WEB-"+identity("visitor",asked["visitor"])+" "+person).strip(),"source_title":CHAT},
                     fields=["question","answer"],order_by="turn_number desc",limit_page_length=6)[::-1]]
            system=rules.call_instructions(company_name(),language,gender(profile["ai_voice"])=="male",str(doc.instructions or "")[:4000],
                                           knowledge(data["sources"] or ([] if pages or not saved["source"] else [saved["source"]]),"English + Urdu"),data["lead"] and not data["ask"],pages.overview(8000) if pages else "",person,not data["urdu"],earlier,business_rules.card(own),own["web"],here(),meets)
            models=choices(profile["ai_model"],own["web"]);skip="engage-site-model"+("-web" if own["web"] else "")
            # What did not connect for the last visitor is left out for an hour.
            step=max(attempt,int(frappe.cache.get_value(skip) or 0))
            if attempt:
                step=max(step,int(frappe.cache.get_value("engage-site-step:"+call) or 0)+1)
                if step>=len(models):return {"failed":True}
                frappe.cache.set_value(skip,step,expires_in_sec=3600)
            step=min(step,len(models)-1);model,web=models[step]
            setup=prepare(model,profile["ai_voice"],system,pages=pages is not None,lead=data["lead"] and not data["ask"],web=web,meet=meets)
            seconds=data["voice_minutes"]*60
            frappe.cache.set_value("engage-site-step:"+call,step,expires_in_sec=900)
            frappe.cache.set_value("engage-site-call:"+call,json.dumps([language,model,person]),expires_in_sec=seconds+900)
            result=licensed_provider_call("engage.voice_preview",["site-call",call,step],agent.name,
                {"language":language,"seconds":seconds,"model":model},lambda:ticket(gemini_setup.load(),setup,seconds),confirmed=lambda r:r.get("verified") is True)
            forget("call not started")
            return {"token":result["token"],"seconds":seconds,"first":rules.first_words(language,bool(earlier) and not data["urdu"])}
        except Exception as exc:
            frappe.db.rollback();frappe.clear_messages()
            note("call not started",exc)
            frappe.db.commit()
            return {"failed":True,"again":attempt<3}


@frappe.whitelist(allow_guest=True,methods=["POST"])
def look():
    """The AI on a voice call asks for a fact. Only text of the owner's public website comes back."""
    asked=body("key","visitor","id","query")
    data=enter(asked["key"])
    if data["voice"] is not True or not re.fullmatch(r"[0-9a-f]{32}",str(asked["visitor"])) or not re.fullmatch(r"[0-9a-f]{32}",str(asked["id"])) or not isinstance(asked["query"],str):
        frappe.throw("Invalid message",frappe.PermissionError)
    call=identity("call",asked["visitor"],asked["id"])
    if not frappe.cache.get_value("engage-site-call:"+call) or count("look:"+call,3600)>rules.LOOKUPS:return {"results":[]}
    own=business.load()
    pages=site_learn.index(business.websites(own)) if own["learn"] else None
    return {"results":pages.find(asked["query"]) if pages else []}


@frappe.whitelist(allow_guest=True,methods=["POST"])
def meet():
    """The AI on a voice call checks a time or saves a meeting request."""
    asked=body("key","visitor","id","topic","date","time","timezone","how","confirmed")
    data=enter(asked["key"])
    if data["voice"] is not True or not re.fullmatch(r"[0-9a-f]{32}",str(asked["visitor"])) or not re.fullmatch(r"[0-9a-f]{32}",str(asked["id"])):
        frappe.throw("Invalid message",frappe.PermissionError)
    call=identity("call",asked["visitor"],asked["id"]);own=business.load()
    if not frappe.cache.get_value("engage-site-call:"+call) or count("meet-call:"+call,3600)>rules.LOOKUPS or not meetings.offered(own):return {"result":"not possible now","note":"Nothing was saved. Say that the team will get in touch."}
    with as_owner():return arrange(asked,own,identity("visitor",asked["visitor"]),call,True)


@frappe.whitelist(allow_guest=True,methods=["POST"])
def heard():
    """The text of a finished call, once, for the Chat page. It comes from the visitor's browser."""
    asked=body("key","visitor","id","lines",most=65536)
    enter(asked["key"])
    try:lines=rules.call_lines(asked["lines"])
    except ValueError:lines=None
    if lines is None or not re.fullmatch(r"[0-9a-f]{32}",str(asked["visitor"])) or not re.fullmatch(r"[0-9a-f]{32}",str(asked["id"])):
        frappe.throw("Invalid message",frappe.PermissionError)
    call=identity("call",asked["visitor"],asked["id"])
    key=frappe.cache.make_key("engage-site-call:"+call)
    started=frappe.cache.get_value("engage-site-call:"+call)
    # Only a call that this site started, and only its first report.
    if not started or frappe.cache.delete(key)!=1:return {"saved":False}
    language,model,person=[*json.loads(started),""][:3]
    from abenext_engage.chat_test_policy import MODE
    with as_owner():
        try:
            for number,(question,reply) in enumerate(lines):
                doc=frappe.get_doc({"doctype":CONV,"session_label":("WEB-"+identity("visitor",asked["visitor"])+" "+person).strip(),"language":language,"question":question or ("Call from the website" if not number else "(no words heard)"),
                    "answer":reply or "(no answer)","match_status":"AI assisted","source_title":CALL,"mode":MODE,"ai_model":model,"turn_number":number+1,"usage_json":"null"})
                doc.flags.engage_ai_exchange=True
                doc.insert(ignore_permissions=True,set_name=identity("call-line",call,number))
            frappe.db.commit()
            return {"saved":True}
        except Exception as exc:
            frappe.db.rollback();frappe.clear_messages()
            frappe.log_error("Engage: website call text not saved",problem(exc))
            frappe.db.commit()
            return {"saved":False}


@frappe.whitelist(allow_guest=True,methods=["POST"])
def leave():
    """A visitor's name and number become a contact. Nobody is called by this."""
    asked=body("key","visitor","name","phone","agree")
    data=enter(asked["key"])
    if data["lead"] is not True or not re.fullmatch(r"[0-9a-f]{32}",str(asked["visitor"])):frappe.throw("Not available",frappe.PermissionError)
    if asked["agree"] is not True:return {"message":"Please tick that we may contact you."}
    zone=str(frappe.db.get_single_value("System Settings","time_zone") or "UTC")
    try:
        person=rules.text(asked["name"],100,"The name").replace("\n"," ")
        number=rules.phone(asked["phone"],zone)
    except ValueError as exc:return {"message":str(exc)}
    if not person:return {"message":"Write your name."}
    if count("leave:"+address(),3600)>5 or count("leave-day:"+frappe.utils.nowdate(),86400)>200:return {"message":"Please try again later."}
    with as_owner():
        try:
            save_contact(asked["visitor"],person,number)
            return {"saved":True}
        except Exception as exc:
            frappe.db.rollback();frappe.clear_messages()
            note("contact not saved",exc);frappe.db.commit()
            return {"message":"This could not be saved. Please try again later."}


# ---------------------------------------------------------------- owner side
def public(data):
    from abenext_engage.agent_api import require_admin
    require_admin()
    own=str(frappe.local.site)
    return {k:v for k,v in data.items() if k!="key"}|{"today":messages_today(),"calls_today":min(data["voice_daily"],calls_today()),"website":site_learn.status(business.websites()),"problem":frappe.cache.get_value("engage-site-problem"),
        "code":'<script async src="https://'+own+'/assets/abenext_engage/chat.js" data-key="'+data["key"]+'"></script>' if data["key"] else "","ball_original":rules.DEFAULT["ball_colors"]}


@frappe.whitelist(methods=["GET"])
def owner_settings():
    return public(settings())


@frappe.whitelist(methods=["POST"])
def save_settings(values):
    from abenext_engage.agent_api import require_admin
    from abenext_engage.e1_policy import attempt_lock
    from abenext_engage.engage_license_api import require_writable
    from abenext_engage.gemini_setup import protected_post
    from abenext_engage.provider_credentials import private_dir
    from frappe.installer import update_site_config
    require_admin()
    if not protected_post():frappe.throw("Protected request required",frappe.PermissionError)
    require_writable()
    try:
        new=rules.validate(values,valid_id)
        saved=channel()
        try:agent=agent_of(saved)
        except ValueError:raise ValueError("Website chat works with Google Gemini. Choose an agent that uses it, and save the channel.") from None
        try:knowledge(new["sources"] or [x for x in [saved["source"]] if x],"English + Urdu" if new["voice"] else agent.language)
        except ValueError:raise ValueError("The chosen knowledge is too long for the chat. Choose fewer entries.") from None
        if new["voice"]:
            from abenext_engage.gemini_site_call import prepare
            from abenext_engage.live_phone_api import selected
            try:
                profile=selected(agent.name)[1];prepare(profile["ai_model"],profile["ai_voice"],"x")
            except Exception:raise ValueError("This agent has no Gemini voice yet. Choose the voice and model in AI Configuration.") from None
    except FileNotFoundError:return {"saved":False,"reason":"Save the channel first."}
    except ValueError as exc:return {"saved":False,"reason":str(exc)}
    with attempt_lock(private_dir()):
        old=settings()
        new["key"]=old["key"] or frappe.generate_hash(length=32)
        if new!=old:update_site_config(rules.SETTING,new)
    reading=business.websites()
    if business.load()["learn"] and reading and not site_learn.status(reading)["pages"]:site_learn.start(reading)
    return {"saved":True,**public(new)}
