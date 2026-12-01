import json
import unittest
from pathlib import Path
from urllib.parse import urlsplit

from abenext_engage.provider_catalog import CATALOG, PROVIDERS


class CatalogTests(unittest.TestCase):
    def test_catalog_consistent_with_schema(self):
        path = Path(__file__).resolve().parents[1] / "abenext_engage/abx_engage/doctype/abx_engage_agent/abx_engage_agent.json"
        fields = json.loads(path.read_text())["fields"]
        options = next(field["options"] for field in fields if field["fieldname"] == "voice_provider")
        self.assertEqual(tuple(options.split("\n")), PROVIDERS)
        self.assertEqual(len(set(PROVIDERS)), len(PROVIDERS))

    def test_manual_complete(self):
        for entry in CATALOG:
            self.assertGreaterEqual(len(entry["steps"]), 4)
            if entry["name"] != "Other":
                self.assertEqual(urlsplit(entry["url"]).scheme, "https")
            else:
                self.assertEqual(entry["url"], "")

    def test_requested_providers_and_region_categories(self):
        self.assertIn("Voxtelesys", PROVIDERS)
        self.assertIn("Microsoft Teams Phone", PROVIDERS)
        self.assertNotIn("Skype", PROVIDERS)
        by_name = {entry["name"]: entry for entry in CATALOG}
        self.assertEqual(by_name["Voxtelesys"]["region"], "US")
        self.assertEqual(by_name["Zong"]["region"], "PK")
        self.assertEqual(by_name["Gamma"]["region"], "GB")
        self.assertEqual(by_name["Other"]["region"], "GLOBAL")

    def test_expanded_catalog(self):
        self.assertEqual(len(CATALOG),34)
        for name in ("PTCL","Nayatel","Multinet","Wateen","3CX","Asterisk","DIDWW"):
            self.assertIn(name,PROVIDERS)
