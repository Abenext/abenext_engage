import unittest
from pathlib import Path
from jinja2 import Environment, select_autoescape
from abenext_engage.provider_catalog import CATALOG

ROOT = Path(__file__).resolve().parents[1]


class DashboardTests(unittest.TestCase):
    def render(self, enabled=False, attempts=None):
        template = Environment(autoescape=select_autoescape(default=True)).from_string(
            (ROOT / "abenext_engage/www/engage.html").read_text()
        )
        return template.render(test_enabled=enabled, attempts=attempts or [], voice_catalog=CATALOG)

    def test_locked_preview(self):
        html = self.render()
        self.assertIn("Disabled on this site", html)
        self.assertIn("Access unverified", html)
        self.assertIn("Pending verification", html)
        self.assertEqual(html.count(' disabled title='), 4)
        self.assertEqual(html.count(' disabled title='), 4)
        self.assertNotIn("Test environment</span>", html)
        self.assertIn("engage.css?v=0.1.13", html)

    def test_isolated_state_and_escaping(self):
        self.assertIn("Not started", self.render(True))
        html = self.render(True, [{"status": "<script>", "carrier_status": "completed"}])
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn("<script>", html)
        self.assertIn("completed", html)

    def test_no_private_attempt_exposure_in_preview(self):
        self.assertNotIn("SECRET_MARKER", self.render(False, [{"status": "SECRET_MARKER"}]))

    def test_setup_guide_is_read_only(self):
        html = self.render()
        self.assertIn('<details class="setup-guide"', html)
        self.assertIn("abenext_engage.proof.review", html)
        self.assertIn("Setup instructions only", html)
        guide = html.split('<details class="setup-guide"', 1)[1].split("</details>", 1)[0]
        self.assertNotIn("<form", guide)
        self.assertNotIn("<script", guide)
        self.assertIn('id="agent-form"', html)

    def test_country_selection_options(self):
        html = self.render()
        for label in ("Pakistan", "United Kingdom (London)", "United States (USA)", "Other country / region"):
            self.assertIn(label, html)
        self.assertIn('id="voice-provider"', html)
        self.assertIn("No automatic routing or fallback", html)

    def test_every_provider_has_manual(self):
        html = self.render()
        for entry in CATALOG:
            self.assertIn('data-provider="' + entry["name"] + '"', html)
            self.assertIn('data-select-provider="' + entry["name"] + '"', html)
        self.assertEqual(html.count('class="provider-manual"'), len(CATALOG))

    def test_directory_visible_before_acceptance_gate(self):
        html = self.render()
        self.assertIn('href="#voice-providers"', html)
        self.assertLess(html.index('id="voice-providers"'), html.index('id="acceptance"'))
        self.assertIn('id="provider-region-filter"', html)
        self.assertIn('id="directory-provider-select" disabled', html)
        self.assertIn('id="provider-dialog"', html)
        self.assertIn('data-directory-panel="Voxtelesys"', html)
        self.assertIn('data-directory-panel="Skype"', html)
        self.assertNotIn('data-select-provider="Skype"', html)
        self.assertIn("How to configure a provider", html)


    def test_directory_survives_missing_or_stale_worker_context(self):
        template = Environment(autoescape=select_autoescape(default=True)).from_string(
            (ROOT / "abenext_engage/www/engage.html").read_text()
        )
        for context in ({}, {"voice_catalog": []}, {"voice_catalog": [{"name": "OLD"}]}):
            html = template.render(test_enabled=False, attempts=[], **context)
            self.assertEqual(html.count('data-directory-region='), len(CATALOG) + 1)
            for entry in CATALOG:
                self.assertIn('value="' + entry["name"] + '"', html)
            self.assertIn('data-directory-panel="Zong"', html)
            self.assertIn('data-directory-panel="Voxtelesys"', html)
            self.assertIn('id="directory-provider-source"', html)
            self.assertIn('Select country first', html)
            self.assertNotIn('data-directory-panel="OLD"', html)
            self.assertIn("Draft session token unavailable", html)

    def test_compact_directory_initial_state(self):
        html = self.render()
        directory = html.split('<section class="studio provider-directory"', 1)[1].split('<section class="panel" id="acceptance"', 1)[0]
        self.assertNotIn('class="directory-grid"', directory)
        self.assertIn('<option value="">Select country / region</option>', directory)
        self.assertIn('id="directory-provider-select" disabled', directory)
        self.assertIn('<dialog id="provider-dialog"', directory)
        self.assertNotIn('<dialog open', directory)
        self.assertEqual(directory.count('data-directory-panel='), len(CATALOG) + 1)
        for entry in CATALOG:
            self.assertIn('data-directory-panel="' + entry["name"] + '" hidden', directory)
