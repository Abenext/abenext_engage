"""Meeting requests from the website chat and website calls: pure rules, no records and no network."""
import datetime as dt
import re
from zoneinfo import ZoneInfo

MEETING="meeting_request"
MINUTES=(15,30,45,60,90)
CALL_MINUTES=15            # what a planned follow-up call keeps busy
NOTICE=dt.timedelta(hours=1)
AHEAD=dt.timedelta(days=60)
UTC=dt.timezone.utc
HOW={"online":"Online","phone":"Phone call","visit":"Visit"}


def hours(value):
    found=re.fullmatch(r"(\d{1,2})-(\d{1,2})",str(value or "").strip())
    start,end=(int(found[1]),int(found[2])) if found else (0,0)
    if not 0<=start<end<=24:raise ValueError("The last meeting hour must be later than the first.")
    return start,end


def start_of(date,time,zone):
    """The moment that a visitor means, in UTC."""
    from abenext_engage.e2_policy import local_due
    day,clock=local_due(str(date or "").strip(),str(time or "").strip(),zone)
    return dt.datetime.combine(dt.date.fromisoformat(day),dt.time.fromisoformat(clock).replace(second=0),ZoneInfo(zone)).astimezone(UTC)


def inside(start,minutes,zone,span):
    from abenext_engage.calling_hours import SAT,SUN,WEEKEND
    tz=ZoneInfo(zone);a=start.astimezone(tz);b=(start+dt.timedelta(minutes=minutes)).astimezone(tz)
    if a.weekday() in WEEKEND.get(zone,{SAT,SUN}):return False
    first=a.hour*60+a.minute;last=b.hour*60+b.minute+(1440 if b.date()>a.date() else 0)
    return span[0]*60<=first and last<=span[1]*60


def check(start,minutes,now,zone,span,busy):
    """free, past, far, closed or taken. busy: [(start, end), ...] in UTC."""
    if start<now+NOTICE:return "past"
    if start>now+AHEAD:return "far"
    if not inside(start,minutes,zone,span):return "closed"
    end=start+dt.timedelta(minutes=minutes)
    return "taken" if any(a<end and start<b for a,b in busy) else "free"


def nearest(start,minutes,now,zone,span,busy,most=3):
    """Free times close to the wished one, in the order of time."""
    tz=ZoneInfo(zone);begin=min(max(start,now+NOTICE),now+AHEAD)
    day=max(begin-dt.timedelta(days=1),now).astimezone(tz).date();found=[]
    for offset in range(12):
        for half in range(48):
            slot=dt.datetime.combine(day+dt.timedelta(days=offset),dt.time(half//2,half%2*30),tz).astimezone(UTC)
            if check(slot,minutes,now,zone,span,busy)=="free":found.append(slot)
    return sorted(sorted(found,key=lambda s:abs(s-start))[:most])


def words(start,zone):
    local=start.astimezone(ZoneInfo(zone))
    return local.strftime("%A, ")+str(local.day)+local.strftime(" %B %Y, ")+str(local.hour%12 or 12)+local.strftime(":%M %p")+" ("+zone.rsplit("/",1)[-1].replace("_"," ")+" time)"


def both(start,zone,other):
    """The company's time, and the client's when the clocks differ."""
    text=words(start,zone)
    try:same=start.astimezone(ZoneInfo(other)).utcoffset()==start.astimezone(ZoneInfo(zone)).utcoffset()
    except Exception:same=True
    return text if same else text+", that is "+words(start,other)


def line(value,most):
    """One plain line from a visitor or the AI."""
    return " ".join(re.sub(r"[\x00-\x1f\x7f<>]"," ",value if isinstance(value,str) else "").split())[:most].strip()


def link(value):
    from urllib.parse import urlsplit
    value=str(value or "").strip()
    if not value:return ""
    try:part=urlsplit(value)
    except ValueError:part=None
    if not part or part.scheme!="https" or not part.hostname or "." not in part.hostname or part.username or len(value)>300 or re.search(r"[\s<>\"']",value):
        raise ValueError("Paste the whole meeting link. It begins with https://")
    return value


# What the AI hears back. It never learns what else is planned.
ANSWERS={"past":"This time is over or less than one hour away.","far":"Meetings can be requested up to 60 days ahead.",
         "closed":"This is outside the company's meeting hours.","taken":"This time is already taken. Do not say by what or whom."}


def rules(lead,voice):
    return ("Meetings: when the visitor wants a meeting, demo, appointment or visit, take a request with the function "+MEETING+". You need the subject, the day, the time, and whether it is online, by phone or a visit; ask only for what is missing, one question at a time. "
        "Work out the date from today's date below. First call it with confirmed false: it checks the calendar, where planned calls, follow-ups and other meetings already stand. "
        "If the time is free, repeat day, date and time in your answer and ask whether that is right; then wait. Only when the visitor has said yes "+("after that" if voice else "in the next message")+", call it again with the same date and time and confirmed true. "
        "If the time is not free, offer the free times that came back. Never say a time is free or taken without calling the function. "
        "When it is saved, say that the request has reached the team and that they confirm it by email. It is a request: never say that the meeting is fixed, booked or confirmed, and never invent a meeting link."
        +(" If the function says that contact details are missing, "+("show the form first." if voice else "ask the visitor to leave name and number with the button under the chat first.") if lead else ""))


def declaration():
    text=lambda about:{"type":"STRING","description":about}
    return {"name":MEETING,"description":"Checks whether a time is free for a meeting with the company's team, and after the visitor's yes saves the request. The team confirms it later.",
        "parameters":{"type":"OBJECT","properties":{"topic":text("What the meeting is about, a few words"),"date":text("YYYY-MM-DD"),"time":text("24-hour HH:MM"),
            "timezone":text("IANA name, only if the visitor named another place or time zone than the company's, for example Asia/Dubai"),
            "how":{"type":"STRING","enum":list(HOW)},"confirmed":{"type":"BOOLEAN","description":"true only after the visitor said yes to exactly this day and time"}},
            "required":["topic","date","time","confirmed"]}}


def calendar(uid,start,minutes,subject,place,now):
    """A small calendar file for the client's email."""
    stamp=lambda t:t.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")
    safe=lambda t:str(t).replace("\\","\\\\").replace(";","\\;").replace(",","\\,").replace("\n","\\n")
    lines=["BEGIN:VCALENDAR","VERSION:2.0","PRODID:-//Abenext Engage//EN","METHOD:PUBLISH","BEGIN:VEVENT","UID:"+uid,"DTSTAMP:"+stamp(now),"DTSTART:"+stamp(start),
           "DTEND:"+stamp(start+dt.timedelta(minutes=minutes)),"SUMMARY:"+safe(subject),*(["LOCATION:"+safe(place)] if place else []),"END:VEVENT","END:VCALENDAR"]
    out=[]
    for one in lines:
        # Lines longer than 75 bytes are folded.
        raw=one.encode()
        while len(raw)>73:
            cut=73
            while raw[cut]&0xC0==0x80:cut-=1
            out.append(raw[:cut].decode());raw=b" "+raw[cut:]
        out.append(raw.decode())
    return "\r\n".join(out)+"\r\n"
