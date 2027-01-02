app_name = "abenext_engage"
app_title = "Abenext Engage"
app_publisher = "Abenext"
app_description = "Intelligent voice and chat agents - internal E1 proof"
app_license = "Internal development only; final license terms pending owner decision"
app_email = "hello@abenext.com"

# Simulation only; the gate returns without work on mixed or non-enabled sites.
scheduler_events = {"cron": {"* * * * *": ["abenext_engage.execution_scheduler.tick","abenext_engage.engage_license_api.reconcile_live_usage"], "0 */6 * * *": ["abenext_engage.engage_license_api.refresh_v2"]}}

# Initialize missing site encryption only during authorized installation.
before_install = "abenext_engage.install_setup.before_install"

# Commercial entitlement enforcement, confined to Engage documents and RPCs.
before_request = ["abenext_engage.engage_license_api.guard_request"]
# Answers the website chat on the websites that the owner listed.
after_request = ["abenext_engage.site_chat.cors"]
doc_events = {"*": {event: "abenext_engage.engage_license_api.guard_document" for event in ("validate","on_submit","on_cancel","on_trash","before_update_after_submit")}}

# Conversation History is now the list on the Chat page.
# Follow-ups shows what the queue and the list of scheduled callbacks showed.
website_redirects = [{"source": "/engage_conversations", "target": "/engage_chat"},
                     {"source": "/engage_queue", "target": "/engage_followups"}, {"source": "/engage_execution", "target": "/engage_followups"}]
