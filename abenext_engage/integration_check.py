"""Explicit isolated-site transaction smoke test. Never run on an existing customer site."""
import datetime as dt
from uuid import uuid4
import frappe
from abenext_engage.e6_policy import DOCTYPES
from abenext_engage.e2_api import require_admin

CONFIRMATION = "ISOLATED_EMPTY_TEST_SITE"


def guard(site, apps, user, flag, confirmation):
    if (confirmation != CONFIRMATION or user != "Administrator"
            or set(apps) != {"frappe", "abenext_engage"}
            or site.lower().rstrip(".") == "abenext.com"
            or flag not in (None, 0, "0", False)):
        raise RuntimeError("Use a separate empty Frappe-only test site with E1 flag disabled")


def ensure(condition, message):
    if not condition:
        raise RuntimeError(message)


def run(confirmation=None):
    """CLI only; call application services directly, not through HTTP."""
    require_admin()
    guard(frappe.local.site, frappe.get_installed_apps(), frappe.session.user,
          frappe.conf.get("abenext_engage_e1_test"), confirmation)
    from abenext_engage import provider_api, agent_api, e2_api, e3_api, e4_api, e5_api, e6_api
    from abenext_engage.release_check import verify
    from frappe.utils import nowdate
    verify()
    # No existing workflow/evidence data allowed. Settings singleton is not modified.
    normal = [name for name in DOCTYPES if name not in ("ABX Engage Settings","ABX Engage AI Settings")]
    for name in normal:
        if frappe.db.count(name):
            raise RuntimeError("Smoke test requires empty records: " + name)
    token = uuid4().hex[:12].upper()
    label = "TEST-" + token
    checks = []
    def passed(name):
        checks.append(name)
    try:
        provider = provider_api.save_provider(label, "Pakistan", "Custom SIP / PBX",
                                               "SIP Trunk", sip_host="sip.example.invalid",
                                               sip_port="5061", sip_transport="TLS")
        agent = agent_api.save_agent(label, "English + Urdu", "Test greeting", "Fictional test only",
                                     provider_connection=provider["name"])
        ensure(agent["provider_connection"] == provider["name"] and agent["voice_provider"] == "Custom SIP / PBX", "Provider link failed")
        ensure(any(r["name"] == agent["name"] for r in agent_api.list_agents()), "Agent read failed")
        passed("provider_agent_link")
        contact = e2_api.save_record("contacts", {"contact_name":label,"reference":label,
                                     "company_name":"Fictional Company","timezone":"Asia/Karachi","status":"Active"})
        review = e2_api.save_record("reviews", {"contact":contact["name"],"agent":agent["name"],
                                    "review_title":label,"outcome":"Commitment made","summary":"Fictional review","status":"Reviewed"})
        due = (dt.date.fromisoformat(nowdate()) + dt.timedelta(days=2)).isoformat()
        schedule = {"contact":contact["name"],"subject":label,"due_date":due,
                    "due_time":"09:30:00","timezone":"Asia/Karachi","status":"Pending"}
        commitment = e2_api.save_record("commitments", {**schedule,"call_review":review["name"]})
        follow = e2_api.save_record("followups", {**schedule,"commitment":commitment["name"],"notes":"Fictional"})
        listed = e2_api.list_records("followups")["rows"]
        ensure(any(r["name"] == follow["name"] and r["due_time"] == "09:30:00" for r in listed), "Stored due time read failed")
        passed("contact_review_commitment_followup")
        rule_values={"rule_name":label,"action_type":"Callback","lead_minutes":0,
                     "max_retries":2,"retry_minutes":30,"status":"Draft"}
        rule=e3_api.save_rule(rule_values)
        queue=e3_api.queue_preview(rule["name"])["rows"]
        ensure(any(r["name"] == follow["name"] and r["state"]=="Scheduled" for r in queue), "Queue preview failed")
        ensure(e3_api.retry_preview(rule["name"],follow["name"],"No answer",1)["state"]=="Retry planned","Retry simulation failed")
        ensure(e3_api.retry_preview(rule["name"],follow["name"],"Uncertain",0)["state"]=="Blocked","Unsafe retry simulation")
        passed("queue_and_retry")
        question="What is the fictional test code "+token+"?"
        source=e4_api.save_knowledge({"title":label,"source_type":"FAQ","language":"English",
                                     "question":question,"content":"Fictional answer "+token,"status":"Ready for Preview"})
        exchange=e4_api.ask(label,"English",question)
        ensure(exchange["knowledge_source"]==source["name"] and exchange["match_status"]=="FAQ match","Knowledge retrieval failed")
        ensure(any(r["name"]==exchange["name"] for r in e4_api.list_conversations()["rows"]),"History read failed")
        passed("knowledge_chat_history")
        plan=e5_api.save_plan({"plan_name":label,"voice_minutes":100,"chat_exchanges":50,
                               "currency_code":"USD","monthly_price":"10.00","status":"Draft"})
        ensure(plan["status"]=="Draft","Plan activation must remain locked")
        report=e5_api.report(nowdate(),nowdate())
        ensure(report["groups"]["chat"]["total"]==1 and report["groups"]["followups"]["total"]==1
               and report["commercial_enabled"] is False and report["actual_charges"] is None,"Report count or commercial gate failed")
        ensure(bool(e6_api.get_settings()["default_timezone"]),"Settings unavailable")
        passed("reports_plan_settings")
        # Verify direct service authorization; this is not an HTTP/CSRF test.
        frappe.set_user("Guest")
        try:
            for method in (agent_api.list_agents,provider_api.list_providers,e3_api.list_rules,
                           e4_api.list_conversations,e5_api.list_plans,e6_api.get_settings):
                try:
                    method()
                except frappe.PermissionError:
                    continue
                raise RuntimeError("Guest access was not denied")
        finally:
            frappe.set_user("Administrator")
        passed("guest_service_denial")
    finally:
        frappe.db.rollback()
    for name in normal:
        ensure(frappe.db.count(name)==0,"Rollback check failed: "+name)
    return {"checks":checks,"rollback_verified":True,"http_test":"pending",
            "live_call":"not attempted","commercial_release":False}
