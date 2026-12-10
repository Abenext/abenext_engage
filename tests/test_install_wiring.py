import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class InstallWiringTests(unittest.TestCase):
    def test_hook_and_installer(self):
        self.assertIn('before_install = "abenext_engage.install_setup.before_install"',(ROOT/"abenext_engage/hooks.py").read_text())
        source=(ROOT/"release/install.py").read_text()
        self.assertLess(source.index('"install-app", APP'),source.index('"abenext_engage.install_setup.ensure_ready"'))
        self.assertLess(source.index('"abenext_engage.install_setup.ensure_ready"'),source.index('archive.unlink()'))
    def test_private_runtime_and_artifact_bootstrap(self):
        source=(ROOT/"release/install.py").read_text()
        self.assertIn('cmd(venv / "bin/python", "-m", "unittest", "discover", "-s", "tests", "-v", cwd=apps / APP)',source)
        self.assertIn('cmd(venv / "bin/python", "-m", "pip", "install", "Jinja2==3.1.6")',source)
        self.assertLess(source.index('media/prepare_live_storage.py'),source.index('abenext_engage.gui_check.server_check'))
        self.assertIn('private, "--initialize")',source)
        self.assertIn('test_common_voice_playback.js',source)
        self.assertIn('test_engage_status.js',source)

    def test_staged_media_is_optional_and_locked(self):
        source=(ROOT/"release/install.py").read_text()
        self.assertIn("--stage-media-port",source)
        self.assertIn("--smoke-locked",source)
        self.assertIn("media-supervisor.conf",source)
        plan=(ROOT/"release/live_service_plan.py").read_text()
        self.assertIn("p=plan(bench,site,listen)",plan)
        self.assertIn("proc.terminate()",plan)

    def test_no_web_key_bootstrap(self):
        self.assertNotIn("@frappe.whitelist",(ROOT/"abenext_engage/install_setup.py").read_text())
