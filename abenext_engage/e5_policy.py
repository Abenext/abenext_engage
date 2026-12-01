"""Local analytics and non-commercial plan scenario validation."""
import datetime as dt
import re
from decimal import Decimal
from abenext_engage.e2_policy import text_value
from abenext_engage.e3_policy import integer

PLAN_FIELDS = ("plan_name", "voice_minutes", "chat_exchanges", "currency_code", "monthly_price", "status")
# Explicit allowlist; no E1 evidence, personal details or arbitrary report queries.
REPORTS = (
    ("providers", "ABX Engage Voice Provider", "status", ("Draft",)),
    ("agents", "ABX Engage Agent", "status", ("Draft",)),
    ("contacts", "ABX Engage Contact", "status", ("Active", "Inactive")),
    ("reviews", "ABX Engage Call Review", "outcome", ("Reached", "No answer", "Follow-up required", "Commitment made", "Declined", "Other")),
    ("commitments", "ABX Engage Commitment", "status", ("Pending", "Fulfilled", "Cancelled")),
    ("followups", "ABX Engage Follow Up", "status", ("Pending", "Completed", "Cancelled")),
    ("rules", "ABX Engage Automation Rule", "status", ("Draft", "Paused")),
    ("knowledge", "ABX Engage Knowledge", "status", ("Draft", "Ready for Preview", "Archived")),
    ("chat", "ABX Engage Conversation", "match_status", ("FAQ match", "Document excerpt", "No match", "Ambiguous FAQ", "AI assisted")),
)


def validate_plan(values):
    if not isinstance(values, dict) or set(values) - set(PLAN_FIELDS):
        raise ValueError("Invalid plan fields")
    currency = values.get("currency_code")
    price = values.get("monthly_price")
    if not isinstance(currency, str) or not re.fullmatch(r"[A-Z]{3}", currency):
        raise ValueError("Enter a three-letter currency code")
    if not isinstance(price, str) or not re.fullmatch(r"(?:0|[1-9][0-9]{0,7})(?:\.[0-9]{1,4})?", price):
        raise ValueError("Enter a nonnegative decimal price, up to four decimal places")
    if values.get("status") not in ("Draft", "Archived"):
        raise ValueError("Plans are illustrative drafts only")
    return {"plan_name":text_value(values.get("plan_name"),100,True),
            "voice_minutes":integer(values.get("voice_minutes"),0,999999),
            "chat_exchanges":integer(values.get("chat_exchanges"),0,999999),
            "currency_code":currency,"monthly_price":format(Decimal(price),"f"),
            "status":values["status"]}


def date_range(start, end):
    if not all(isinstance(v,str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}",v) for v in (start,end)):
        raise ValueError("Use YYYY-MM-DD dates")
    try:
        a,b=dt.date.fromisoformat(start),dt.date.fromisoformat(end)
        if not 0 <= (b-a).days <= 365:
            raise ValueError("Select a date range of at most 366 days")
        return a.isoformat()+" 00:00:00",(b+dt.timedelta(days=1)).isoformat()+" 00:00:00"
    except OverflowError as exc:
        raise ValueError("Invalid date range") from exc


def report_group(count, doctype, field, categories, start, end):
    base=[["creation",">=",start],["creation","<",end]]
    total=count(doctype,base)
    breakdown={category:count(doctype,base+[[field,"=",category]]) for category in categories}
    # Counts are separate read queries, not a transactionally frozen snapshot.
    return {"total":total,"breakdown":breakdown}
