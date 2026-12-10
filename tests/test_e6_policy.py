import json
import unittest
from pathlib import Path
from abenext_engage.e6_policy import DEFAULTS, DOCTYPES, ROUTES, validate_settings

ROOT=Path(__file__).resolve().parents[1]/"abenext_engage"


class E6Tests(unittest.TestCase):
    def test_defaults_and_validation(self):
        self.assertEqual(validate_settings(DEFAULTS),DEFAULTS)
        self.assertEqual(validate_settings({**DEFAULTS,"default_timezone":"Asia/Karachi"})["default_timezone"],"Asia/Karachi")
        for change in ({"default_timezone":"invalid/zone"},{"default_language":"Other"},{"commercial_enabled":True},{"workspace_name":"<script>"}):
            with self.assertRaises(ValueError):
                validate_settings({**DEFAULTS,**change})

    def test_company_profile(self):
        values={**DEFAULTS,"company_name":"Example Co","company_website":"https://example.com","company_country":"Pakistan","support_email":"help@example.com"}
        self.assertEqual(validate_settings(values),values)
        for change in ({"company_website":"file:///etc/passwd"},{"company_website":"https://user:pass@example.com"},{"support_email":"invalid"}):
            with self.assertRaises(ValueError):
                validate_settings({**values,**change})

    def test_schema_inventory_and_permissions(self):
        schemas=[json.loads(p.read_text()) for p in (ROOT/"abx_engage"/"doctype").glob("*/*.json")]
        self.assertEqual(set(DOCTYPES),{s["name"] for s in schemas})
        for schema in schemas:
            self.assertEqual(schema["permissions"],[])
        self.assertEqual(len(DOCTYPES),14)

    def test_route_inventory_and_gate_reuse(self):
        routes={p.stem for p in (ROOT/"www").glob("engage*.html")}
        self.assertEqual(routes,{r[0] for r in ROUTES}|{"engage_commitments"})
        for route,_ in ROUTES:
            if route not in ("engage","engage_history"):
                self.assertIn("from abenext_engage.www.engage import get_context",(ROOT/"www"/(route+".py")).read_text())
        self.assertEqual(len(ROUTES),23)
        self.assertEqual(dict(ROUTES)["engage_provider_setup"], 'id="provider-cancel-new"')
        self.assertEqual(dict(ROUTES)["engage_agent_setup"], 'id="agent-back-link"')
