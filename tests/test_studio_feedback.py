from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]/"abenext_engage"
class StudioFeedbackTests(unittest.TestCase):
    def test_consent_rows(self):
        css=(ROOT/"public/engage.css").read_text()
        html=(ROOT/"templates/engage/workspace.html").read_text()
        self.assertIn("#voice-studio .studio-consent-group{display:flex;flex-direction:column;",css)
        for field in ("telephone-wizard-consent","telephone-wizard-artifacts"):
            self.assertIn('class="studio-check-row" for="'+field+'"',html)
        self.assertIn("browser_consent_rows",(ROOT/"public/gui_check.js").read_text())
    def test_explicit_states(self):
        for name in ("voice_turn.js","telephone_wizard.js","gui_check.js","common_voice.js","voice_lab.js"):
            code=(ROOT/"public"/name).read_text()
            self.assertIn("dataset.testState",code)
            self.assertIn('"working"',code)
            self.assertIn('"success"',code)
        self.assertIn('res.ok&&d?.queued===true?"Attempt Queued', (ROOT/"public/telephone_wizard.js").read_text())
