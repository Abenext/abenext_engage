import unittest
from pathlib import Path
from jinja2 import Environment, FileSystemLoader, select_autoescape
from abenext_engage.provider_catalog import CATALOG

ROOT = Path(__file__).resolve().parents[1]


class DashboardTests(unittest.TestCase):
    def render(self, page="engage", enabled=False, attempts=None, **context):
        env = Environment(loader=FileSystemLoader(ROOT / "abenext_engage"),
                          autoescape=select_autoescape(default=True))
        return env.get_template("www/" + page + ".html").render(
            test_enabled=enabled, attempts=attempts or [], **context)

    def test_client_setup_runtime_and_license_status(self):
        html=self.render("engage_onboarding")
        self.assertIn('id="e6-preview-setup"',html)
        for control in ("runtime","media","authorization","license"):
            self.assertEqual(html.count('id="e6-'+control+'-state"'),1)
        for route in ("engage_ai_settings","engage_studio","engage_licensing"):
            self.assertIn('href="/'+route+'"',html)
        api=(ROOT/"abenext_engage/e6_api.py").read_text()
        self.assertIn("runtime_health()",api)
        self.assertIn("local_health()",api)
        self.assertIn("runtime_state()",api)
        self.assertIn('"commercial_enabled":False',api)

    def test_authorization_refresh_preserves_unsaved_policy(self):
        renewal=(ROOT/"abenext_engage/public/live_renewal.js").read_text()
        phone=(ROOT/"abenext_engage/public/live_phone.js").read_text()
        self.assertIn("engage-live-authorization-refreshed",renewal)
        self.assertIn("engage-live-authorization-refreshed",phone)
        self.assertIn("if(busy||!loaded||policyDirty||!agent.value)return;",phone)
        self.assertIn('rev!==revision',phone)
        self.assertIn('Not applicable: ',phone)

    def test_list_filters_and_queue_initial_load(self):
        shared=(ROOT/"abenext_engage/public/engage_lists.js").read_text()
        queue=(ROOT/"abenext_engage/public/e3_workspace.js").read_text()
        api=(ROOT/"abenext_engage/e3_api.py").read_text()
        self.assertIn("toolbar.append(control)",shared)
        self.assertIn('["e3-queue-rule","e3-state-filter"]',shared)
        self.assertIn("attachControl(originalSearch)",shared)
        self.assertIn("eligible.length===1",queue)
        self.assertIn("selectedRule?{rule:selectedRule}:{}",queue)
        self.assertIn("def queue_preview(rule=None):",api)
        self.assertIn("bool(config and callbacks_enabled()",api)

    def test_callback_feedback_in_queue_row(self):
        html=self.render("engage_queue")
        self.assertIn("<th>Reason</th><th>Actions</th>",html)
        self.assertIn("e3_workspace.js?v=0.1.122&amp;ui=4",html)
        js=(ROOT/"abenext_engage/public/e3_workspace.js").read_text()
        self.assertIn("plan.eligible===false",js)
        self.assertIn("note(plan.reason",js)
        self.assertIn("engage-callback-reason",js)
        self.assertIn('EngageNotice.confirm(text,"Authorize scheduled callback")',js)
        self.assertNotIn('EngageNotice.report("Callback not confirmed.',js)

    def test_shared_three_dot_record_actions(self):
        pages=("engage_providers","engage_agents","engage_history","engage_contacts",
               "engage_reviews","engage_commitments","engage_followups","engage_automation",
               "engage_queue","engage_execution","engage_knowledge","engage_conversations","engage_plans")
        for page in pages:
            html=self.render(page)
            self.assertIn("engage_lists.js?v=0.1.122&amp;ui=16",html)
            self.assertIn('class="provider-table"',html)
        js=(ROOT/"abenext_engage/public/engage_lists.js").read_text()
        css=(ROOT/"abenext_engage/public/engage.css").read_text()
        for token in ("engage-row-menu-trigger","engage-original-row-action","rowEntries",
                      "control.click()","disabledControl(control)","viewSummary"):
            self.assertIn(token,js)
        self.assertIn(".engage-row-menu{position:fixed",css)

    def test_shared_progress_on_workspace_pages(self):
        for page in ("engage","engage_agents","engage_providers","engage_studio","engage_ai_settings","engage_contacts","engage_billing"):
            self.assertIn("engage_progress.js?v=0.1.122", self.render(page))

    def test_shared_connect_desk_field_palette(self):
        css=(ROOT/"abenext_engage/public/engage.css").read_text()
        for token in ("--desk-field:#eaf3fc","--desk-field-required:#e0edf9","--desk-field-border:#c5d8ed","--desk-field-focus:#93b8db","border-right:3px solid #6b9bd0","border-right:3px solid #cec8ef"):
            self.assertIn(token,css)
        self.assertIn("body.engage-workspace",css)
        self.assertIn('<body class="engage-workspace">',self.render("engage_ai_settings"))
        self.assertIn("appearance:none;-webkit-appearance:none;background-color:var(--desk-field)",css)
        self.assertIn("--desk-control-height:38px",css)
        self.assertIn("#fff0f5",css)

    def test_ai_configuration_connected_workflow(self):
        html=self.render("engage_ai_settings")
        for field in ("ai-step-1","ai-step-2","ai-step-3","ai-progress-count","ai-provider","ai-model","ai-voice","gemini-key","ai-save","ai-test"):
            self.assertEqual(html.count('id="'+field+'"'),1)
        self.assertIn('class="engage-field-grid"',html)
        self.assertIn('id="ai-settings-form"',html)
        self.assertLess(html.index('id="ai-save"'),html.index('</form>',html.index('id="ai-settings-form"')))
        self.assertGreater(html.index('id="ai-test"'),html.index('</form>',html.index('id="ai-settings-form"')))
        css=(ROOT/"abenext_engage/public/engage.css").read_text()
        self.assertIn("min-height:38px",css)
        self.assertIn(".engage-process-step[data-state=running]",css)

    def test_dashboard_locked_preview(self):
        html = self.render()
        for text in ("Engage", "Dashboard", "Status unavailable", "Pending verification"):
            self.assertIn(text, html)
        self.assertEqual(html.count(' disabled title='), 4)
        self.assertIn("engage.css?v=0.1.161", html)
        self.assertNotIn('id="agent-form"', html)
        self.assertNotIn('id="provider-dialog"', html)
        self.assertIn("These values are read from this site", html)
        self.assertNotIn("OpenAI Realtime</p>", html)
        self.assertNotIn("Twilio Voice</p>", html)

    def test_isolated_state_and_escaping(self):
        self.assertIn("Not started", self.render(enabled=True))
        html = self.render(enabled=True, attempts=[{"status":"<script>","carrier_status":"completed"}])
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn("<script>", html)

    def test_no_private_attempt_exposure_in_preview(self):
        self.assertNotIn("SECRET_MARKER", self.render(attempts=[{"status":"SECRET_MARKER"}]))

    def test_setup_guide_is_read_only(self):
        html = self.render()
        guide = html.split('<details class="setup-guide"', 1)[1].split("</details>", 1)[0]
        self.assertIn("abenext_engage.proof.review", guide)
        self.assertNotIn("<form", guide)

    def test_provider_page(self):
        html = self.render("engage_providers")
        self.assertIn('id="directory-provider-select" disabled', html)
        self.assertIn('id="provider-dialog"', html)
        self.assertIn('data-directory-panel="Voxtelesys"', html)
        self.assertIn('data-directory-panel="Skype"', html)
        self.assertNotIn('data-select-provider="Skype"', html)
        self.assertIn('id="provider-form" hidden', html)
        self.assertIn('id="provider-list-body"', html)
        self.assertIn('id="provider-new-section" hidden', html)
        self.assertIn('Save Configuration', html)
        self.assertEqual(html.count('data-directory-region='), len(CATALOG) + 1)
        self.assertNotIn('id="agent-form"', html)
        self.assertNotIn('id="acceptance"', html)
        for entry in CATALOG:
            self.assertIn('data-directory-panel="' + entry["name"] + '" hidden', html)

    def test_provider_page_survives_stale_context(self):
        for context in ({}, {"voice_catalog":[]}, {"voice_catalog":[{"name":"OLD"}]}):
            html = self.render("engage_providers", **context)
            self.assertEqual(html.count('data-directory-region='), len(CATALOG) + 1)
            self.assertNotIn('data-directory-panel="OLD"', html)

    def test_provider_setup_has_separate_page_and_shared_controls(self):
        listing=self.render("engage_providers")
        setup=self.render("engage_provider_setup")
        self.assertIn('data-provider-view="list"',listing)
        self.assertIn('id="provider-new-section" hidden',listing)
        self.assertIn('data-provider-view="setup"',setup)
        self.assertIn('id="provider-list-view" hidden',setup)
        self.assertIn('class="provider-dialog engage-provider-detail"',setup)
        self.assertIn('id="provider-cancel-new"',setup)
        for control in ("provider-region-filter","directory-provider-select","provider-form","connection-save","twilio-account-form","common-account-form"):
            self.assertEqual(setup.count('id="'+control+'"'),1)
        js=(ROOT/"abenext_engage/public/provider_directory.js").read_text()
        self.assertIn('window.location.assign("/engage_provider_setup"',js)
        self.assertIn('dialog.show()',js)
        self.assertNotIn('dialog.showModal()',js)
        self.assertIn('navigate(row.name)',js)
        self.assertIn('window.location.assign("/engage_providers")',js)

    def test_shared_record_editor_actions_and_busy_feedback(self):
        js=(ROOT/"abenext_engage/public/engage_workspace.js").read_text()
        css=(ROOT/"abenext_engage/public/engage.css").read_text()
        self.assertIn('save.setAttribute("form",form.id)',js)
        self.assertIn('footer.prepend(save)',js)
        self.assertIn('cancel.textContent="Cancel"',js)
        self.assertIn('button[aria-busy="true"]:not([data-test-state])',css)
        for prefix,pages in (("e2",("contacts","reviews","commitments","followups")),("e3",("automation",)),("e4",("knowledge",)),("e5",("plans",)),("e6",("settings",))):
            for page in pages:
                html=self.render("engage_"+page)
                self.assertEqual(html.count('id="'+prefix+'-form"'),1)
                self.assertEqual(html.count('id="'+prefix+'-save"'),1)
            script=(ROOT/("abenext_engage/public/"+prefix+"_workspace.js")).read_text()
            self.assertIn('id("'+prefix+'-save").setAttribute("aria-busy","true")',script)
            self.assertIn('id("'+prefix+'-save").removeAttribute("aria-busy")',script)

    def test_provider_compact_list_and_progress(self):
        listing=self.render("engage_providers")
        setup=self.render("engage_provider_setup")
        self.assertNotIn("Saved provider connections",listing)
        self.assertNotIn("Search saved connections",listing)
        self.assertIn('class="provider-compact-search"',listing)
        self.assertIn('id="provider-details-next"',setup)
        form=setup.split('<form id="provider-form" hidden>',1)[1].split('</form>',1)[0]
        self.assertLess(form.index('id="connection-name"'),form.index('id="connection-country"'))
        self.assertLess(form.index('id="connection-country"'),form.index('id="connection-type"'))
        js=(ROOT/"abenext_engage/public/provider_directory.js").read_text()
        self.assertIn('mark(choicePanel,"done")',js)
        self.assertIn('if(!form.reportValidity())return;mark(form,"done")',js)
        css=(ROOT/"abenext_engage/public/engage.css").read_text()
        self.assertIn('#provider-form{grid-template-columns:repeat(3,minmax(0,1fr))',css)

    def test_agents_page_has_all_draft_fields_and_manuals(self):
        html = self.render("engage_agents")
        self.assertIn('id="agent-form"', html)
        self.assertIn('id="voice-provider"', html)
        self.assertIn("Draft session token unavailable", html)
        self.assertNotIn('id="provider-dialog"', html)
        for entry in CATALOG:
            self.assertIn('data-provider="' + entry["name"] + '"', html)
        self.assertEqual(html.count('class="provider-manual"'), len(CATALOG))

    def test_studio_is_read_only(self):
        html = self.render("engage_studio")
        self.assertIn('id="studio-agent" disabled', html)
        self.assertNotIn('id="agent-form"', html)
        self.assertNotIn('id="provider-dialog"', html)
        self.assertIn("Saved greeting preview only. No agent instructions are sent to AI.", html)

    def test_sidebar_on_every_page(self):
        for page in ("engage", "engage_providers", "engage_studio", "engage_agents"):
            html = self.render(page)
            for url in ("/engage", "/engage_providers", "/engage_studio", "/engage_agents"):
                self.assertIn('href="' + url + '"', html)
            self.assertEqual(html.count('aria-current="page"'), 1)
            self.assertIn("Call History", html)

    def test_e1_history_never_shows_evidence_on_mixed_site(self):
        html = self.render("engage_history", e1_summary={"evidence_available":True,"carrier_status":"SECRET_MARKER"})
        self.assertIn("Call evidence is not accessible on this site.", html)
        self.assertNotIn("SECRET_MARKER", html)
        self.assertIn('id="call-history"', html)

    def test_agent_actions_and_model_summary(self):
        html=self.render("engage_agents")
        for control in ("agent-new","agent-save","agent-cancel","agent-delete","agent-delete-confirm","agent-ai-model","agent-ai-voice"):
            self.assertEqual(html.count('id="'+control+'"'),1)
        self.assertIn('class="engage-agent-ai-summary"',html)
        self.assertLess(html.index('id="agent-new"'),html.index('id="agent-form"'))
        self.assertIn('id="agent-save" type="submit" disabled',html)
        js=(ROOT/"abenext_engage/public/studio.js").read_text()
        self.assertIn("requestDelete(row)",js)
        self.assertIn("expected_modified:item.modified",js)
        self.assertIn('byId("agent-cancel").addEventListener',js)
        self.assertIn('save.setAttribute("aria-busy","true")',js)

    def test_agent_connection_selector(self):
        self.assertIn('id="agent-connection" disabled', self.render("engage_agents"))

    def test_e2_pages_are_separate_and_no_live_actions(self):
        for kind in ("contacts", "reviews", "followups"):
            html = self.render("engage_" + kind)
            self.assertIn('data-e2-kind="' + kind + '"', html)
            self.assertIn('id="e2-new" type="button" class="directory-open" disabled', html)
            self.assertIn("Saving a follow-up does not authorize a call." if kind=="followups" else "No calls, messages or reminders are sent.", html)
            self.assertNotIn('id="provider-dialog"', html)
            self.assertNotIn('id="agent-form"', html)
            self.assertEqual(html.count('aria-current="page"'), 1)

    def test_central_route_approval_controls(self):
        html=self.render("engage_licensing")
        for control in ("live-license-approve","live-license-consent","live-license-charge"):
            self.assertIn('id="'+control+'" disabled',html)
        api=(ROOT/"abenext_engage/engage_license_api.py").read_text()
        self.assertIn("APPROVE_SIGNED_CENTRAL_ROUTE",api)
        self.assertIn('if (route["agent"],route["digest"])!=(agent,route_digest):',api)
        self.assertIn("require_writable()",api)
        self.assertIn("claim_operation(*args",api)
        self.assertNotIn("grant=fetch_grant",api)
        self.assertNotIn('id="live-license-secret"',html)

    def test_outgoing_and_callback_share_contact_master(self):
        html=self.render("engage_studio")
        self.assertIn('placeholder="Select a contact" maxlength="16" readonly',html)
        js=(ROOT/"abenext_engage/public/live_operator.js").read_text()
        self.assertIn("await loadContacts()",js)
        self.assertIn("contact_id:chosen.contact_id",js)
        api=(ROOT/"abenext_engage/live_operator_api.py").read_text()
        self.assertIn('get_list("ABX Engage Contact"',api)
        self.assertEqual(api.count("selected_contact_number(contact_id)!=number"),2)
        callback=(ROOT/"abenext_engage/execution_api.py").read_text()
        self.assertIn('get_value("ABX Engage Contact",row.contact',callback)

    def test_live_contact_master_picker(self):
        html=self.render("engage_studio")
        self.assertIn('id="live-phone-contact"',html)
        self.assertIn('id="live-phone-contact-note"',html)
        js=(ROOT/"abenext_engage/public/live_phone.js").read_text()
        self.assertIn("numbers.readOnly=masterMode",js)
        self.assertIn("approved_contact:masterMode?contact.value",js)
        self.assertIn("Separate owner acceptance is required",js)

    def test_live_renewal_controls(self):
        html=self.render("engage_studio")
        self.assertIn('id="live-renewal-panel"',html)
        self.assertIn('id="live-renewal-confirm" disabled',html)
        self.assertIn('id="live-renewal-expiry"',html)
        js=(ROOT/"abenext_engage/public/live_renewal.js").read_text()
        self.assertIn("RENEW_SAME_OWNER_ROUTE_90_MINUTES",js)
        self.assertIn("No call is started by renewal.",js)
        self.assertIn('EngageNotice.confirm(text,"Renew live authorization")',js)

    def test_unified_followup_form(self):
        for page in ("engage_followups","engage_commitments"):
            html=self.render(page)
            self.assertIn('data-e2-kind="followups"',html)
            self.assertIn('id="e2-call_review"',html)
            self.assertIn('id="e2-commitment" data-e2-field="commitment" type="hidden"',html)
            self.assertNotIn('href="/engage_commitments"',html)
            self.assertNotIn('<h2>Commitments</h2>',html)

    def test_ai_commitment_review_in_existing_history(self):
        html=self.render("engage_history")
        self.assertIn("live_history.js?v=0.1.122&amp;ui=3",html)
        js=(ROOT/"abenext_engage/public/live_history.js").read_text()
        self.assertIn("Review AI Follow-up",js)
        self.assertIn('commitmentApi("commitment_preview"',js)
        self.assertIn('EngageNotice.confirm(text,"Create reviewed follow-up")',js)
        self.assertIn('commitmentApi("create_commitment"',js)
        self.assertIn("No call will be scheduled or sent.",js)

    def test_direct_callback_from_existing_lists(self):
        for page in ("engage_commitments","engage_followups"):
            self.assertIn("e2_workspace.js?v=0.1.150&amp;ui=15",self.render(page))
        js=(ROOT/"abenext_engage/public/e2_workspace.js").read_text()
        api=(ROOT/"abenext_engage/execution_api.py").read_text()
        self.assertIn("Schedule AI Callback",js)
        self.assertIn('callbackApi("direct_callback_options"',js)
        self.assertIn('callbackApi("callback_preview"',js)
        self.assertIn('EngageNotice.confirm(text,"Authorize scheduled callback")',js)
        self.assertIn('callbackApi("authorize_callback"',js)
        self.assertIn("def direct_callback_options(kind,name):",api)
        self.assertIn('if len(linked)!=1:',api)
        self.assertIn('if not callbacks_enabled():',api)

    def test_contact_number_policy_feedback(self):
        for page in ("engage_contacts","engage_commitments","engage_followups","engage_reviews"):
            self.assertIn("e2_workspace.js?v=0.1.150&amp;ui=15",self.render(page))
        js=(ROOT/"abenext_engage/public/e2_workspace.js").read_text()
        self.assertIn('mobilePolicy(id("e2-mobile_number"))',js)
        self.assertIn('mobilePolicy(id("e2-contact-new-mobile"))',js)
        self.assertIn("numbers.includes(field.value)",js)
        self.assertIn("live authorization and callback consent still required",js)

    def test_contact_mobile_and_timezone_selectors(self):
        html=self.render("engage_contacts")
        self.assertIn('id="e2-mobile_number"',html)
        self.assertIn('data-e2-column="mobile_number"',html)
        for kind in ("contacts","commitments","followups"):
            self.assertIn('<select id="e2-timezone"',self.render("engage_"+kind))
        for kind in ("reviews","commitments","followups"):
            html=self.render("engage_"+kind)
            self.assertIn('name="mobile_number"',html)
            self.assertIn('<select id="e2-contact-new-timezone"',html)

    def test_inline_contact_creation_on_linked_pages(self):
        for kind in ("reviews","commitments","followups"):
            html=self.render("engage_"+kind)
            self.assertEqual(html.count('id="e2-contact-dialog"'),1)
            self.assertIn('id="e2-contact-form"',html)
            self.assertIn('name="contact_name"',html)
            self.assertIn('name="reference"',html)
            self.assertIn('name="timezone"',html)
            self.assertIn('form="e2-contact-form"',html)
            self.assertIn("Save Contact",html)
            self.assertIn("No calls or messages are sent.",html)
        self.assertNotIn('id="e2-contact-dialog"',self.render("engage_contacts"))

    def test_e3_pages(self):
        for page,kind in (("automation","rules"),("queue","queue")):
            html=self.render("engage_"+page)
            self.assertIn('data-e3-page="'+kind+'"',html)
            self.assertIn("e3_workspace.js?v=0.1.122",html)
            self.assertNotIn('id="e2-form"',html)
            self.assertEqual(html.count('aria-current="page"'),1)

    def test_e4_pages(self):
        for page,kind in (("knowledge","knowledge"),("chat","chat"),("conversations","history")):
            html=self.render("engage_"+page)
            self.assertIn('data-e4-page="'+kind+'"',html)
            self.assertIn("e4_workspace.js?v=0.1.152",html)
            self.assertEqual(html.count('aria-current="page"'),1)
            self.assertNotIn('id="provider-dialog"',html)
        self.assertIn("Offline retrieval · Not AI",self.render("engage_chat"))
        self.assertIn("<option>Ready</option>",self.render("engage_knowledge"))

    def test_e5_pages(self):
        for page in ("reports","billing","plans","licensing"):
            html=self.render("engage_"+page)
            self.assertEqual(html.count('aria-current="page"'),1)
            self.assertNotIn('id="provider-dialog"',html)
            if page!="licensing":
                self.assertIn('data-e5-page="'+page+'"',html)
                self.assertIn("e5_workspace.js?v=0.1.122",html)
        self.assertIn("Not verified for Engage",self.render("engage_licensing"))
        self.assertIn("Not reconciled",self.render("engage_billing"))
        self.assertIn("Illustrative scenarios only",self.render("engage_plans"))

    def test_e6_routes_and_all_declared_pages(self):
        from abenext_engage.e6_policy import ROUTES
        for route,marker in ROUTES:
            html=self.render(route)
            self.assertIn(marker,html)
            self.assertEqual(html.count('aria-current="page"'),1)
        self.assertIn("No customer registration",self.render("engage_onboarding"))
        self.assertIn("Save Settings",self.render("engage_settings"))

    def test_provider_test_controls_no_secret_fields(self):
        html=self.render('engage_providers')
        self.assertIn('id="connection-test" disabled',html)
        self.assertIn('id="connection-credential-panel"',html)
        self.assertIn('id="connection-authorize"',html)
        self.assertIn('id="twilio-account-form" autocomplete="off" hidden',html)
        self.assertIn('id="twilio-token" type="password"',html)

    def test_ai_configuration_no_browser_secret(self):
        html=self.render('engage_ai_settings')
        self.assertIn('id="ai-settings"',html)
        self.assertIn('id="ai-test" disabled',html)
        self.assertIn('id="gemini-key" type="password"',html)
        self.assertIn('id="gemini-key-section" class="workspace-summary" hidden',html)

    def test_voice_studio_local_and_isolated_controls(self):
        html=self.render('engage_studio')
        self.assertIn('id="mic-start"',html)
        self.assertIn('id="mic-playback"',html)
        self.assertIn('id="common-voice-run" class="directory-open" disabled',html)
        self.assertNotIn('id="voice-test"',html)
        self.assertIn('No microphone upload, telephone call or customer data',html)

    def test_speech_lab_is_not_a_public_start_action(self):
        html=self.render('engage_studio')
        self.assertIn('id="studio-speech-lab"',html)
        self.assertIn('This website does not start the lab',html)
        self.assertNotIn('ws://127.0.0.1:8766',html)

    def test_execution_monitor_locked_by_default(self):
        html=self.render('engage_execution')
        self.assertIn('id="execution-monitor"',html)
        self.assertIn('id="exec-controls" hidden',html)
        self.assertIn('No telephone calls, messages or notifications are sent.',html)

    def test_phase8_controls(self):
        self.assertIn('id="e4-import" type="file"',self.render('engage_knowledge'))
        html=self.render('engage_chat')
        self.assertIn('id="channel-form" autocomplete="off" hidden',html)
        self.assertIn('id="channel-ai-exchange" type="button" class="studio-reset" disabled',html)
        self.assertIn('Offline retrieval · Not AI',html)

    def test_usage_review_and_calculator(self):
        html=self.render('engage_billing')
        self.assertIn('id="test-usage-meter"',html)
        self.assertIn('id="cost-calculate"',html)
        self.assertIn('Not reconciled',html)
        self.assertIn('Commercial access locked',html)

    def test_phase_readiness(self):
        self.assertIn('id="e6-phase-rows"',self.render('engage_onboarding'))

    def test_professional_module_labels(self):
        html=self.render()
        self.assertIn("<h2>Voice Provider</h2>",html)
        self.assertNotIn("E1 test carrier",html)
        for route in ("engage_contacts","engage_automation","engage_chat","engage_billing","engage_onboarding","engage_studio"):
            self.assertNotRegex(self.render(route),r">E[1-6] · ")
        self.assertIn("Live calling is locked",html)

    def test_provider_setup_manuals_collapsed(self):
        html = self.render("engage_providers")
        self.assertEqual(html.count('<details class="provider-setup-manual">'), len(CATALOG))
        self.assertNotIn('<details class="provider-setup-manual" open', html)
        self.assertEqual(html.count('class="provider-setup-manual-body"'), len(CATALOG))
        self.assertIn('id="connection-name"', html)

    def test_provider_manual_chevron_has_icon_class(self):
        html = self.render('engage_providers')
        self.assertEqual(html.count('class="icon manual-chevron"'), len(CATALOG))

    def test_twilio_account_form_locked_default(self):
        html=self.render('engage_providers')
        self.assertIn('id="twilio-account-panel" class="workspace-summary" hidden',html)
        self.assertIn('id="connection-save" type="submit" form="provider-form" disabled',html)
        self.assertNotIn('id="twilio-save"',html)

    def test_provider_delete_feedback(self):
        self.assertIn('id="provider-delete-feedback"',self.render('engage_providers'))

    def test_encryption_readiness_message(self):
        self.assertIn('id="e6-encryption-state"',self.render('engage_onboarding'))

    def test_twilio_save_feedback_is_visible_and_accessible(self):
        html=self.render('engage_providers')
        self.assertEqual(html.count('id="twilio-result"'),1)
        self.assertIn('id="twilio-result" role="status" aria-live="polite" aria-atomic="true"',html)
        self.assertLess(html.index('id="twilio-account-form"'),html.index('id="connection-save"'))
        self.assertLess(html.index('id="connection-save"'),html.index('id="twilio-result"'))
        js=(ROOT/"abenext_engage/public/twilio_account.js").read_text()
        self.assertIn('data.saved===true&&data.configured===true',js)
        self.assertIn('Account configuration saved successfully.',js)

    def test_provider_refresh_and_inline_account_setup(self):
        html=self.render('engage_providers')
        self.assertIn('id="provider-refresh"',html)
        directory=(ROOT/"abenext_engage/public/provider_directory.js").read_text()
        account=(ROOT/"abenext_engage/public/twilio_account.js").read_text()
        self.assertIn('finally{busy=false;render();updateFields();}',directory)
        self.assertIn('engage-account-save-plan',directory)
        self.assertIn('await intent.plan.apply(result)',directory)
        self.assertIn('if(intent.plan)intent.plan.finish()',directory)
        self.assertIn('const preserve=configured&&Object.values(values).every',account)
        self.assertIn('fields.api_base_url.value="https://api.twilio.com"',directory)
        self.assertIn('detail.provider==="Twilio"&&detail.connectionType==="Voice API"',account)
        self.assertIn('typeof capability.encryption_key_format_valid!=="boolean"',account)
        self.assertIn('panel.hidden||busy||!enabled||!csrf',account)

    def test_ai_provider_selection_metadata(self):
        html=self.render('engage_ai_settings')
        self.assertIn('id="ai-provider-description"',html)
        self.assertIn('id="ai-adapter-status"',html)
        self.assertIn('Save Configuration',html)

    def test_ai_configuration_rejects_stale_backend(self):
        js=(ROOT/"abenext_engage/public/ai_settings.js").read_text()
        self.assertIn('data.configuration_revision!==4',js)
        self.assertIn('Application server update required',js)

    def test_common_ai_profile_fields(self):
        html=self.render('engage_ai_settings')
        self.assertIn('id="ai-profile-key" type="password"',html)
        self.assertIn('id="ai-profile-section" class="workspace-summary" hidden',html)

    def test_common_account_existing_popup(self):
        html=self.render("engage_providers")
        self.assertEqual(html.count('id="common-account-panel"'),1)
        self.assertIn('id="common-secret" type="password"',html)
        self.assertIn('id="common-account-form" autocomplete="off" hidden',html)
        self.assertIn('common_provider_account.js?v=0.1.122',html)
        self.assertNotIn('id="common-save"',html)

    def test_consolidated_studio_controls(self):
        html=self.render("engage_studio")
        for field in ("turn-knowledge","turn-remember","turn-context-consent","turn-reset","turn-route-status"):
            self.assertIn('id="'+field+'"',html)
        self.assertIn('id="e2-call_log"',self.render("engage_reviews"))

    def test_messaging_channels_existing_chat(self):
        html=self.render("engage_chat")
        for field in ("chat-channels","channel-type","channel-agent","channel-source","channel-save","channel-test"):
            self.assertIn('id="'+field+'"',html)
        self.assertIn('id="channel-token" type="password"',html)
        self.assertIn('chat_channels.js?v=0.1.154',html)
        self.assertNotIn('id="chat-channels"',self.render("engage_studio"))

    def test_channel_exchange_controls(self):
        html=self.render("engage_chat")
        for field in ("channel-peer","channel-event","channel-new-event","channel-save-exchange","channel-ai-exchange"):
            self.assertIn('id="'+field+'"',html)

    def test_ai_review_existing_form(self):
        html=self.render("engage_reviews")
        for field in ("review-ai-panel","review-ai-generate","review-ai-status"):
            self.assertIn('id="'+field+'"',html)
        self.assertNotIn('id="review-ai-panel"',self.render("engage_chat"))

    def test_channel_verify_button(self):
        self.assertIn('id="channel-verify-connection"',self.render("engage_chat"))

    def test_channel_isolated_send_control(self):
        html=self.render("engage_chat")
        self.assertIn('id="channel-test-send" type="button" class="studio-reset" hidden disabled',html)

    def test_callback_rehearsal_control(self):
        self.assertIn('id="channel-rehearse"',self.render("engage_chat"))

    def test_instagram_test_send_help(self):
        self.assertIn("operator-approved linked Page",self.render("engage_chat"))

    def test_fictional_inbox_control(self):
        self.assertIn('id="channel-queue-rehearsal"',self.render("engage_chat"))

    def test_local_telephone_media_control(self):
        self.assertIn('id="turn-rtp-test"',self.render("engage_studio"))

    def test_local_transport_help(self):
        self.assertIn("SDP and localhost UDP test only",self.render("engage_studio"))

    def test_local_signaling_help(self):
        self.assertIn("local SIP signaling and SHA-256 registration rehearsal",self.render("engage_studio"))

    def test_consolidated_testing_matrix(self):
        self.assertIn('id="e6-milestone-rows"',self.render("engage_onboarding"))
        self.assertIn("Consolidated 12-milestone testing",self.render("engage_onboarding"))

    def test_voice_context_consent_separate_rows(self):
        html=self.render("engage_studio")
        self.assertIn('<div class="studio-consent-group"><label class="studio-check-row" for="turn-remember"><input type="checkbox" id="turn-remember">',html)
        self.assertIn('</span></label><label class="studio-check-row" for="turn-context-consent"><input type="checkbox" id="turn-context-consent">',html)
        self.assertEqual(html.count('id="turn-remember"'),1)
        self.assertEqual(html.count('id="turn-context-consent"'),1)
        css=(ROOT/"abenext_engage/public/engage.css").read_text()
        self.assertIn("studio-consent-group{display:flex;flex-direction:column;",css)

    def test_voice_replay_control(self):
        html=self.render("engage_studio")
        self.assertIn('id="common-voice-replay" class="studio-reset" disabled',html)
        self.assertIn('id="common-voice-audio" controls hidden',html)

    def test_shared_status_asset(self):
        for page in ("engage","engage_studio","engage_chat","engage_providers","engage_onboarding"):
            self.assertIn("engage_status.js?v=0.1.122",self.render(page))

    def test_global_checkbox_theme(self):
        css=(ROOT/"abenext_engage/public/engage.css").read_text()
        self.assertIn('input[type="checkbox"]:checked{background:var(--cta);',css)
        self.assertIn('input[type="checkbox"]:disabled:checked',css)
        self.assertIn('input[type="checkbox"]:focus-visible',css)
        self.assertIn('@media(forced-colors:active)',css)
        for page in ("engage","engage_studio","engage_chat","engage_providers","engage_ai_settings","engage_onboarding"):
            self.assertIn("engage.css?v=0.1.161",self.render(page))

    def test_installation_gui_controls(self):
        html=self.render("engage_studio")
        for field in ("gui-check-run","gui-check-status","gui-check-results"):
            self.assertEqual(html.count('id="'+field+'"'),1)
        self.assertIn("gui_check.js?v=0.1.142",html)
        self.assertNotIn('id="studio-telephone-wizard"',html)
        self.assertNotIn('id="studio-telephone-test"',html)


    def test_live_number_controls(self):
        html=self.render("engage_studio")
        for field in ("live-phone-incoming_mode","live-phone-outgoing_mode","live-phone-blocked","live-outgoing-number","live-outgoing-contacts","live-outgoing-preflight"):
            self.assertEqual(html.count('id="'+field+'"'),1)
        self.assertIn('id="live-phone-start-outgoing" class="directory-open" disabled',html)
        self.assertEqual(html.count('id="live-phone-start-outgoing"'),1)
        self.assertEqual(html.count('id="live-phone-outgoing"'),1)
        self.assertIn('type="checkbox" id="live-phone-outgoing"',html)
        self.assertIn('for="live-phone-outgoing"',html)

    def test_sharefile_style_shared_accordion(self):
        css=(ROOT/"abenext_engage/public/engage.css").read_text()
        js=(ROOT/"abenext_engage/public/engage_workspace.js").read_text()
        self.assertIn(".engage-process-step:not([open])>summary{background:transparent;border-color:transparent",css)
        self.assertIn(".engage-process-step:not([open])>.engage-process-body{display:none!important}",css)
        self.assertIn("background:#fff0f5;border-color:#f3dce5",css)
        self.assertIn("background:#fafbfc",css)
        self.assertIn('step.setAttribute("name",name)',js)
        self.assertIn("if(other!==step)other.open=false",js)
        self.assertIn('document.querySelectorAll(".engage-process")',js)

    def test_live_setup_workflow_and_visible_stop_controls(self):
        html=self.render("engage_studio")
        for n in range(1,5):
            self.assertEqual(html.count('id="live-step-'+str(n)+'"'),1)
        self.assertNotIn('class="engage-call-stages"',html)
        safety=html.split('class="engage-live-safety engage-live-control-card"',1)[1].split('<script',1)[0]
        self.assertIn('id="live-phone-end-call"',safety)
        self.assertIn('id="live-operator-stop"',safety)
        self.assertEqual(html.count('id="live-phone-save"'),1)
        js=(ROOT/"abenext_engage/public/engage_workspace.js").read_text()
        self.assertIn("Voice testing & preview",js)
        self.assertIn("Messaging & AI connection",js)
        self.assertIn("Usage & cost review",js)

    def test_live_call_controls(self):
        html=self.render("engage_studio")
        self.assertEqual(html.count('id="live-phone-end-call"'),1)
        self.assertEqual(html.count('id="live-active-call"'),1)
        self.assertIn('id="live-phone-end-call" disabled',html)
        self.assertNotIn('id="studio-telephone-test"',html)
