"""Rules for follow-up calls approved in advance. No records and no dialling."""
import datetime as dt

ROUNDS=2
TOLERANCE=dt.timedelta(minutes=5)
LATE=dt.timedelta(hours=2)
DAY=dt.timedelta(hours=23,minutes=30)


def must_ask(outcomes):
    """Nobody answered the last approved follow-ups: do not keep calling without the owner."""
    return len(outcomes)>=ROUNDS and all(x in ("No answer","Busy") for x in outcomes[:ROUNDS])


def slot(call,now,is_open):
    """wait, due, late (still today, move it to now) or missed."""
    if call>now:return "wait"
    if now-call<=TOLERANCE-dt.timedelta(minutes=1):return "due"
    return "late" if is_open and now-call<=LATE else "missed"


def outlook(plan,now,*,allowed,live,rule,auto,ask,problem=None,open_now=True,checked=True):
    """What will happen to a pending follow-up, for the list."""
    def out(text,approve=False,kind="info"):return {"call_note":text,"call_note_kind":kind,"call_can_approve":approve,"call_can_renew":False,"call_link":""}
    if not allowed:return out("Follow-up calls are off. Turn them on in Voice Studio, step 2.",kind="warning")
    if not rule:return out("Add a callback rule in Automation first.",kind="warning")
    if problem or not plan:return out(problem or "This follow-up cannot be called.",kind="warning")
    if now-plan["call"]>(LATE if auto else TOLERANCE):
        # Calling first: a new time alone would not help while it is off.
        if not live:return {**out("Not called. Calling is off: turn it on in Voice Studio, step 3, then set a new time here.",kind="warning"),"call_link":"/engage_studio"}
        return {**out("The time has passed without a call."+("" if auto else " It was not approved in time."),kind="warning"),"call_can_renew":True,"call_renew_label":"Call Now" if open_now else "Call in Working Hours"}
    local=dt.datetime.fromisoformat(plan["local"])
    when=str(local.day)+local.strftime(" %b, %H:%M")+(" (working hours)" if plan["call"]!=plan["planned"] else "")
    if not live:return {**out("Calling is off. Turn it on in Voice Studio, step 3. Call time: "+when+".",kind="warning"),"call_link":"/engage_studio"}
    if not checked and now>=plan["call"]:return out("This call is due, but the server is not starting planned calls. The server administrator must restart the voice service.",kind="warning")
    if (ask or not auto) and plan["call"]-now>DAY:
        # One approval covers at most the next 24 hours.
        return out("Planned for "+when+". You can approve the call from one day before.")
    if ask:return out("No answer to the last "+str(ROUNDS)+" follow-ups. Approve this call yourself to try again: "+when+".",True,"warning")
    if auto:return out("Will be called in the next few minutes." if plan["call"]<=now else "Will be called at "+when+".",kind="success")
    return out("Needs your approval to be called at "+when+".",True,"warning")
