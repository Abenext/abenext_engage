"""Working hours in the country being called. Pure rules, no records and no dialling."""
import datetime as dt
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

SETTING="abenext_engage_calling_hours"
DEFAULT=(9,18)
EARLIEST,LATEST=7,21
# A call may start up to five minutes after its planned time.
TOLERANCE=dt.timedelta(minutes=5)

# Country code -> timezone, only for countries with a single working timezone.
# Others (such as +1, +7, +61) use the timezone saved on the contact.
COUNTRIES={
    "+92":"Asia/Karachi","+971":"Asia/Dubai","+966":"Asia/Riyadh","+968":"Asia/Muscat","+974":"Asia/Qatar",
    "+965":"Asia/Kuwait","+973":"Asia/Bahrain","+964":"Asia/Baghdad","+962":"Asia/Amman","+961":"Asia/Beirut",
    "+967":"Asia/Aden","+98":"Asia/Tehran","+93":"Asia/Kabul","+91":"Asia/Kolkata","+880":"Asia/Dhaka",
    "+94":"Asia/Colombo","+977":"Asia/Kathmandu","+90":"Europe/Istanbul","+20":"Africa/Cairo","+27":"Africa/Johannesburg",
    "+263":"Africa/Harare","+260":"Africa/Lusaka","+254":"Africa/Nairobi","+255":"Africa/Dar_es_Salaam","+256":"Africa/Kampala",
    "+234":"Africa/Lagos","+233":"Africa/Accra","+212":"Africa/Casablanca","+44":"Europe/London","+353":"Europe/Dublin",
    "+49":"Europe/Berlin","+33":"Europe/Paris","+39":"Europe/Rome","+31":"Europe/Amsterdam","+32":"Europe/Brussels",
    "+41":"Europe/Zurich","+43":"Europe/Vienna","+46":"Europe/Stockholm","+47":"Europe/Oslo","+45":"Europe/Copenhagen",
    "+48":"Europe/Warsaw","+30":"Europe/Athens","+65":"Asia/Singapore","+60":"Asia/Kuala_Lumpur","+63":"Asia/Manila",
    "+66":"Asia/Bangkok","+84":"Asia/Ho_Chi_Minh","+86":"Asia/Shanghai","+852":"Asia/Hong_Kong","+81":"Asia/Tokyo","+82":"Asia/Seoul",
}
MON,TUE,WED,THU,FRI,SAT,SUN=range(7)
WEEKEND={**dict.fromkeys(("Asia/Karachi","Asia/Kolkata","Asia/Calcutta"),{SUN}),
    **dict.fromkeys(("Asia/Riyadh","Asia/Muscat","Asia/Qatar","Asia/Kuwait","Asia/Bahrain","Asia/Baghdad","Asia/Amman",
                     "Asia/Aden","Asia/Dhaka","Africa/Cairo"),{FRI,SAT}),
    **dict.fromkeys(("Asia/Tehran","Asia/Kabul"),{FRI}),**dict.fromkeys(("Asia/Kathmandu","Asia/Katmandu"),{SAT})}


def hours(value):
    """Saved as "9-18". Anything unreadable falls back to the normal working day."""
    try:start,end=(int(x) for x in str(value).split("-"))
    except ValueError:return DEFAULT
    return (start,end) if EARLIEST<=start<end<=LATEST else DEFAULT


def zone_for(number,saved):
    """The number's own country decides; a wrong timezone on the contact cannot cause a night call."""
    for size in (4,3):
        if isinstance(number,str) and number[:size] in COUNTRIES:return COUNTRIES[number[:size]]
    try:ZoneInfo(saved)
    except (TypeError,ValueError,ZoneInfoNotFoundError):raise ValueError("Contact timezone required") from None
    return saved


def is_open(now,zone,span):
    local=now.astimezone(ZoneInfo(zone))
    return local.weekday() not in WEEKEND.get(zone,{SAT,SUN}) and span[0]<=local.hour<span[1]


def next_open(when,zone,span):
    """The given moment if it is in working hours, otherwise the next opening."""
    tz=ZoneInfo(zone)
    local=when.astimezone(tz)
    for days in range(8):
        day=local.date()+dt.timedelta(days=days)
        if day.weekday() in WEEKEND.get(zone,{SAT,SUN}):continue
        opening=dt.datetime.combine(day,dt.time(span[0]),tz).astimezone(dt.timezone.utc)
        closing=dt.datetime.combine(day,dt.time(span[1]),tz).astimezone(dt.timezone.utc)
        start=max(when,opening)
        if start+TOLERANCE<=closing:return start.astimezone(dt.timezone.utc)
    raise ValueError("Working hours unavailable")
