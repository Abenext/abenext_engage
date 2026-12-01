import json
import unittest
from pathlib import Path
from abenext_engage.ai_provider_policy import catalog, validate_preference, PROVIDERS, PENDING
from abenext_engage.ai_policy import DEFAULTS, validate_settings

class AIProviderTests(unittest.TestCase):
    def test_catalog_and_schema(self):
        self.assertEqual(len(PROVIDERS), 8)
        self.assertEqual([p["name"] for p in catalog() if p["adapter_available"]], ["OpenAI"])
        path=Path(__file__).resolve().parents[1]/"abenext_engage/abx_engage/doctype/abx_engage_ai_settings/abx_engage_ai_settings.json"
        fields={f["fieldname"]:f for f in json.loads(path.read_text())["fields"]}
        self.assertEqual(fields["ai_provider"]["options"].splitlines(),list(PROVIDERS))
        self.assertIn(PENDING, fields["realtime_model"]["options"].splitlines())
        self.assertIn(PENDING, fields["voice"]["options"].splitlines())
    def test_preferences_never_route_to_openai(self):
        self.assertEqual(validate_preference(DEFAULTS),DEFAULTS)
        for provider in PROVIDERS[1:]:
            preference={"ai_provider":provider,"realtime_model":PENDING,"voice":PENDING}
            self.assertEqual(validate_preference(preference),preference)
            with self.assertRaises(ValueError):
                validate_settings(preference)
            with self.assertRaises(ValueError):
                validate_preference({**DEFAULTS,"ai_provider":provider})
        for values in ({**DEFAULTS,"api_key":"secret"},{**DEFAULTS,"ai_provider":"unknown"}):
            with self.assertRaises(ValueError):
                validate_preference(values)
