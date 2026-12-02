"""Static regression guard for actual API call arity (offline CI has no Frappe)."""
import ast
import unittest
from pathlib import Path

class VoiceDispatchTests(unittest.TestCase):
    def test_pair_calls_include_provider(self):
        tree=ast.parse((Path(__file__).resolve().parents[1]/"abenext_engage/voice_turn_api.py").read_text())
        calls=[node for node in ast.walk(tree) if isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id=="pair_configuration"]
        self.assertEqual(len(calls),2)
        self.assertTrue(all(len(node.args)==2 for node in calls))
