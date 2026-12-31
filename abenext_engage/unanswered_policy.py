"""When to try again after an unanswered call. Pure rules, no records and no dialling."""
import datetime as dt
import hashlib
import re
from zoneinfo import ZoneInfo
from abenext_engage.calling_hours import DEFAULT as HOURS,next_open
from abenext_engage.e2_policy import local_due

CHOICES=("off","1h","3h","next_day")
DEFAULT="next_day"
MORNING=10
OUTCOMES={"no-answer":"No answer","busy":"Busy"}


def choice(value):
    return value if value in CHOICES else DEFAULT


def next_due(plan,zone,now,span=HOURS):
    """Local date and time of the next follow-up, in working hours of the country called."""
    if plan not in CHOICES or plan=="off":raise ValueError("Follow-up time required")
    if now.tzinfo is None:raise ValueError("Timezone-aware clock required")
    tz=ZoneInfo(zone)
    if plan=="next_day":
        morning=dt.time(min(max(MORNING,span[0]),span[1]-1))
        for days in range(1,9):
            when=dt.datetime.combine(now.astimezone(tz).date()+dt.timedelta(days=days),morning,tz).astimezone(dt.timezone.utc)
            if next_open(when,zone,span)==when:break
    else:
        when=next_open(now+dt.timedelta(hours=int(plan[:-1])),zone,span)
    local=when.astimezone(tz).replace(second=0,microsecond=0,tzinfo=None)
    for _ in range(3):
        try:return local_due(local.date(),local.time().isoformat(),zone)
        except ValueError:local+=dt.timedelta(hours=1) # clock change in that timezone
    raise ValueError("Follow-up time unavailable")


def follow_up_id(request):
    """One follow-up per call, however often the scheduler sees it."""
    if not isinstance(request,str) or not re.fullmatch(r"out:[0-9a-f]{32}",request):raise ValueError("Outgoing call identity required")
    return hashlib.sha256(("unanswered-v1:"+request).encode()).hexdigest()[:32]
