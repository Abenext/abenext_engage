"""When to try again after an unanswered call. Pure rules, no records and no dialling."""
import datetime as dt
import hashlib
import re
from zoneinfo import ZoneInfo
from abenext_engage.e2_policy import local_due

CHOICES=("off","1h","3h","next_day")
DEFAULT="next_day"
MORNING=dt.time(10,0)
OUTCOMES={"no-answer":"No answer","busy":"Busy"}


def choice(value):
    return value if value in CHOICES else DEFAULT


def next_due(plan,zone,now):
    """Local date and time of the next follow-up in the contact's own timezone."""
    if plan not in CHOICES or plan=="off":raise ValueError("Follow-up time required")
    if now.tzinfo is None:raise ValueError("Timezone-aware clock required")
    tz=ZoneInfo(zone)
    if plan=="next_day":
        local=dt.datetime.combine(now.astimezone(tz).date()+dt.timedelta(days=1),MORNING)
    else:
        local=(now+dt.timedelta(hours=int(plan[:-1]))).astimezone(tz).replace(second=0,microsecond=0,tzinfo=None)
    for _ in range(3):
        try:return local_due(local.date(),local.time().isoformat(),zone)
        except ValueError:local+=dt.timedelta(hours=1) # clock change in that timezone
    raise ValueError("Follow-up time unavailable")


def follow_up_id(request):
    """One follow-up per call, however often the scheduler sees it."""
    if not isinstance(request,str) or not re.fullmatch(r"out:[0-9a-f]{32}",request):raise ValueError("Outgoing call identity required")
    return hashlib.sha256(("unanswered-v1:"+request).encode()).hexdigest()[:32]
