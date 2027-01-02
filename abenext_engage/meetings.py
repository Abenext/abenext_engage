"""Meeting requests: the AI checks the time and saves a request, the owner confirms it.

A request is a follow-up with activity "Meeting". It is never called by the AI.
"""
import datetime as dt
import html
import time
import frappe
from abenext_engage import meeting_policy as rules

FOLLOW="ABX Engage Follow Up"
CONTACT="ABX Engage Contact"
FIELDS=("activity","meeting_state","meeting_how","meeting_minutes","meeting_link","meeting_email")
TROUBLE="engage-meeting-mail-problem"


def now():
    return dt.datetime.now(dt.timezone.utc)


def available():
    return frappe.db.has_column(FOLLOW,"activity")


def offered(profile):
    return profile.get("meetings") is True and available()


def is_meeting(name):
    return available() and frappe.db.get_value(FOLLOW,name,"activity")=="Meeting"


def zone():
    from zoneinfo import ZoneInfo
    for value in (frappe.db.get_single_value("ABX Engage Settings","default_timezone") if frappe.db.exists("DocType","ABX Engage Settings") else "",frappe.db.get_single_value("System Settings","time_zone")):
        try:
            if value and ZoneInfo(str(value)):return str(value)
        except Exception:continue
    return "UTC"


def busy(skip=""):
    """Every pending follow-up and meeting from now on, as (start, end)."""
    today=now().date()
    rows=frappe.get_all(FOLLOW,filters={"status":"Pending","name":["!=",skip],"due_date":["between",[today-dt.timedelta(days=1),today+dt.timedelta(days=75)]]},
                        fields=["due_date","due_time","timezone","activity","meeting_minutes"],limit_page_length=5000)
    out=[]
    for row in rows:
        try:start=rules.start_of(row.due_date,normal(row.due_time),row.timezone)
        except ValueError:continue
        out.append((start,start+dt.timedelta(minutes=(row.meeting_minutes or 30) if row.activity=="Meeting" else rules.CALL_MINUTES)))
    return out


def normal(value):
    from abenext_engage.e2_policy import normalize_time
    return normalize_time(value)


def remember(key,contact,mail):
    """Who this visitor said to be. Only the visitor's own browser has the key."""
    frappe.cache.set_value("engage-site-contact:"+key,[contact,mail],expires_in_sec=86400)


def request(key,address,turn,profile,args,voice=False):
    """One function call of the AI. key belongs to the visitor, turn to this message or call."""
    topic=rules.line(args.get("topic"),85);how=args.get("how") if args.get("how") in rules.HOW else "online"
    who=frappe.cache.get_value("engage-site-contact:"+key)
    if not who or not frappe.db.exists(CONTACT,who[0]):return {"result":"contact details missing","note":"Nothing was saved. The visitor's name and number are needed first."}
    home=zone();minutes=profile["meeting_minutes"];span=rules.hours(profile["meeting_hours"])
    asked=rules.line(args.get("timezone"),60) or home
    try:start=rules.start_of(args.get("date"),args.get("time"),asked)
    except ValueError:return {"result":"not understood","note":"Nothing was saved. Use date YYYY-MM-DD, time HH:MM and a correct time zone name, or ask the visitor again."}
    other=asked if asked!=home else frappe.db.get_value(CONTACT,who[0],"timezone") or home
    when=rules.both(start,home,other)
    mine=frappe.cache.get_value("engage-site-meeting:"+key)
    mine=frappe.db.get_value(FOLLOW,{"name":mine,"activity":"Meeting","status":"Pending"},["name","due_date","due_time","timezone","meeting_state"],as_dict=True) if mine else None
    if mine and rules.start_of(mine.due_date,normal(mine.due_time),mine.timezone)==start:return {"result":"saved","when":when,"note":"This request is already with the team. They confirm it by email."}
    if mine and mine.meeting_state=="Confirmed":return {"result":"already confirmed","note":"This visitor has a confirmed meeting. Nothing was changed. The team must change it: the visitor can answer the confirmation email."}
    taken=busy(mine.name if mine else "")
    state=rules.check(start,minutes,now(),home,span,taken)
    if state!="free":
        return {"result":state,"note":"Nothing was saved. "+rules.ANSWERS[state]+" Offer these free times.","free_times":[rules.both(s,home,other) for s in rules.nearest(start,minutes,now(),home,span,taken)]}
    seen="engage-site-meeting-asked:"+key;before=frappe.cache.get_value(seen);stamp=start.isoformat()
    # A yes can only come after the visitor has heard the time.
    agreed=args.get("confirmed") is True and before and before[0]==stamp and (time.time()-before[2]>=3 if voice else before[1]!=turn)
    if not agreed:
        if not before or before[0]!=stamp:frappe.cache.set_value(seen,[stamp,turn,time.time()],expires_in_sec=86400)
        return {"result":"free","when":when,"minutes":minutes,"note":"Nothing is saved yet. Repeat this day and time to the visitor and ask whether it is right. After the yes, call again with confirmed true."}
    from abenext_engage.channel_budget import private_lock
    from abenext_engage.provider_credentials import private_dir
    from abenext_engage.site_chat import count
    if count("meet:"+key,86400)>4 or count("meet-from:"+address,86400)>8 or count("meet-day:"+frappe.utils.nowdate(),86400)>40:
        return {"result":"not possible now","note":"Nothing was saved. Say that the team will get in touch."}
    for attempt in range(20):
        try:
            with private_lock(private_dir(),"engage-meetings.lock"):
                frappe.db.commit() # a fresh look: another visitor may just have taken this time
                taken=busy(mine.name if mine else "")
                if rules.check(start,minutes,now(),home,span,taken)!="free":
                    return {"result":"taken","note":"Nothing was saved. "+rules.ANSWERS["taken"]+" Offer these free times.","free_times":[rules.both(s,home,other) for s in rules.nearest(start,minutes,now(),home,span,taken)]}
                doc=save(mine,who,topic,how,start,home,minutes,voice)
            break
        except BlockingIOError:time.sleep(.1)
    else:return {"result":"not possible now","note":"Nothing was saved. Ask the visitor to try again in a minute."}
    frappe.cache.set_value("engage-site-meeting:"+key,doc.name,expires_in_sec=30*86400)
    tell_owner(doc,profile,bool(mine))
    return {"result":"saved","when":when,"note":"The request is with the team. They confirm it by email. It is not confirmed yet."}


def save(mine,who,topic,how,start,home,minutes,voice):
    from zoneinfo import ZoneInfo
    local=start.astimezone(ZoneInfo(home))
    values={"contact":who[0],"subject":("Meeting: "+(topic or "from the website"))[:100],"due_date":local.date().isoformat(),"due_time":local.strftime("%H:%M:00"),"timezone":home,"status":"Pending",
            "notes":"Asked for in a website "+("call" if voice else "chat")+". "+rules.HOW[how]+"."+(" Email: "+who[1]+"." if who[1] else ""),
            "activity":"Meeting","meeting_state":"Requested","meeting_how":rules.HOW[how],"meeting_minutes":minutes,"meeting_email":who[1] or ""}
    doc=frappe.get_doc(FOLLOW,mine.name) if mine else frappe.get_doc({"doctype":FOLLOW})
    doc.update(values)
    doc.save(ignore_permissions=True) if mine else doc.insert(ignore_permissions=True)
    frappe.db.commit()
    return doc


def start_time(doc):
    return rules.start_of(doc.due_date,normal(doc.due_time),doc.timezone)


def post(**mail):
    """True when the email left or waits in the queue."""
    try:
        queued=frappe.sendmail(add_unsubscribe_link=0,**mail)
        frappe.db.commit()
        if mail.get("now") and queued and frappe.db.get_value("Email Queue",queued.name,"status")=="Error":raise ValueError("Mail server refused")
        frappe.cache.delete_value(TROUBLE)
        return True
    except Exception as exc:
        frappe.db.rollback();frappe.clear_messages()
        from abenext_engage.site_chat import problem
        frappe.cache.set_value(TROUBLE,frappe.utils.now_datetime().strftime("%d %b, %H:%M"),expires_in_sec=7*86400)
        frappe.log_error("Engage: meeting email not sent",problem(exc));frappe.db.commit()
        return False


def table(rows):
    return "<table cellpadding='6'>"+"".join("<tr><td><b>"+html.escape(a)+"</b></td><td>"+html.escape(str(b))+"</td></tr>" for a,b in rows if b)+"</table>"


def tell_owner(doc,profile,moved):
    if not profile["meeting_email"]:return
    person=frappe.db.get_value(CONTACT,doc.contact,["contact_name","mobile_number"],as_dict=True)
    post(recipients=[profile["meeting_email"]],subject=("New time for a meeting request: " if moved else "Meeting request: ")+str(person.contact_name)[:60],
        message="<p>The AI on your website took a meeting request. It is not confirmed yet.</p>"+table([("Name",person.contact_name),("Mobile",person.mobile_number),("Email",doc.meeting_email),("About",doc.subject.removeprefix("Meeting: ")),("When",rules.words(start_time(doc),doc.timezone)),("How",doc.meeting_how)])
            +'<p><a href="'+html.escape("https://"+str(frappe.local.site)+"/engage_followups")+'">Open Follow-ups to confirm it or to change the time</a></p>')


def explain(rows):
    """One sentence for every pending meeting in the Follow-ups list."""
    for row in rows:
        if row.get("activity")!="Meeting" or row.get("status")!="Pending":continue
        over=False
        try:over=rules.start_of(row["due_date"],row["due_time"],row["timezone"])<now()
        except ValueError:pass
        confirmed=row.get("meeting_state")=="Confirmed"
        row.update(call_note="The meeting time is over. Set the status to Completed." if over and confirmed else "This request was not confirmed in time. Choose a new time." if over else
                   "Meeting confirmed." if confirmed else "Meeting request. The client waits for your answer.",
                   call_note_kind="info" if over and confirmed else "success" if confirmed else "warning",call_can_approve=False,call_can_renew=False,call_link="",
                   meeting_action="Change Meeting" if confirmed else "Answer Request")


def owner(name,expected_modified):
    from abenext_engage.agent_policy import valid_id
    from abenext_engage.business import _owner
    _owner()
    if not valid_id(name) or not is_meeting(name):frappe.throw("Meeting unavailable")
    doc=frappe.get_doc(FOLLOW,name,for_update=True)
    return doc if str(doc.modified)==str(expected_modified) and doc.status=="Pending" else None

CHANGED={"saved":False,"reason":"This meeting was changed. Reload the page."}


@frappe.whitelist(methods=["POST"])
def confirm(name,expected_modified,date,time,minutes,email="",link="",message="",anyway=False):
    """The owner's answer: the time is fixed and the client gets an email with a calendar file."""
    from abenext_engage.business import load
    from abenext_engage.e6_api import company_name
    from abenext_engage.site_chat_policy import email as address
    doc=owner(name,expected_modified)
    if not doc:return CHANGED
    try:
        start=rules.start_of(date,time,doc.timezone);minutes=int(minutes)
        if minutes not in rules.MINUTES:raise ValueError("Choose the length of the meeting.")
        if start<=now():raise ValueError("This time is over. Choose a later one.")
        url=rules.link(link);to=address(email) if str(email or "").strip() else "";said=rules.line(message,500)
    except ValueError as exc:return {"saved":False,"reason":str(exc)}
    end=start+dt.timedelta(minutes=minutes)
    if anyway is not True and any(a<end and start<b for a,b in busy(doc.name)):
        return {"saved":False,"taken":True,"reason":"Another follow-up or meeting is planned at this time."}
    doc.update({"due_date":str(date),"due_time":str(time),"meeting_minutes":minutes,"meeting_link":url,"meeting_email":to,"meeting_state":"Confirmed"})
    doc.save(ignore_permissions=True);frappe.db.commit()
    if not to:return {"saved":True,"mailed":False,"reason":"Confirmed. No email address is saved, so tell the client yourself."}
    person=frappe.db.get_value(CONTACT,doc.contact,["contact_name","timezone"],as_dict=True);company=company_name() or "our team"
    about=doc.subject.removeprefix("Meeting: ");title="Meeting with "+company
    reply=load()["meeting_email"]
    sent=post(recipients=[to],subject="Confirmed: "+title,now=True,**({"reply_to":reply} if reply else {}),
        message="<p>Hello "+html.escape(str(person.contact_name))+",</p><p>your meeting with "+html.escape(company)+" is confirmed."+"</p>"
            +table([("About",about),("When",rules.both(start,doc.timezone,person.timezone or doc.timezone)),("Length",str(minutes)+" minutes"),("How",doc.meeting_how),("Link",url)])
            +("<p>"+html.escape(said)+"</p>" if said else "")+("<p>To change the time, answer this email.</p>" if reply else "")+"<p>"+html.escape(company)+"</p>",
        attachments=[{"fname":"meeting.ics","fcontent":rules.calendar(doc.name+"@"+str(frappe.local.site),start,minutes,title+": "+about,url,now())}])
    return {"saved":True,"mailed":sent,"reason":"Confirmed. The email was sent to "+to+"." if sent else "Confirmed, but the email could not be sent. Check the outgoing Email Account of this site, and tell the client yourself."}


@frappe.whitelist(methods=["POST"])
def decline(name,expected_modified,email="",message=""):
    from abenext_engage.business import load
    from abenext_engage.e6_api import company_name
    from abenext_engage.site_chat_policy import email as address
    doc=owner(name,expected_modified)
    if not doc:return CHANGED
    try:to=address(email) if str(email or "").strip() else "";said=rules.line(message,500)
    except ValueError as exc:return {"saved":False,"reason":str(exc)}
    when=rules.words(start_time(doc),doc.timezone);doc.status="Cancelled"
    doc.save(ignore_permissions=True);frappe.db.commit()
    if not to:return {"saved":True,"mailed":False,"reason":"Cancelled. No email address is saved, so tell the client yourself."}
    person=frappe.db.get_value(CONTACT,doc.contact,"contact_name");company=company_name() or "our team";reply=load()["meeting_email"]
    sent=post(recipients=[to],subject="Your meeting with "+company+" will not take place",now=True,**({"reply_to":reply} if reply else {}),
        message="<p>Hello "+html.escape(str(person))+",</p><p>unfortunately the meeting on "+html.escape(when)+" is not possible.</p>"+("<p>"+html.escape(said)+"</p>" if said else "")+("<p>Answer this email to suggest another time.</p>" if reply else "")+"<p>"+html.escape(company)+"</p>")
    return {"saved":True,"mailed":sent,"reason":"Cancelled. The email was sent to "+to+"." if sent else "Cancelled, but the email could not be sent. Tell the client yourself."}
