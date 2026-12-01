import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class InstallWiringTests(unittest.TestCase):
    def test_hook_and_installer(self):
        self.assertIn('before_install = "abenext_engage.install_setup.before_install"',(ROOT/"abenext_engage/hooks.py").read_text())
        source=(ROOT/"release/install.py").read_text()
        self.assertLess(source.index('"install-app", APP'),source.index('"abenext_engage.install_setup.ensure_ready"'))
        self.assertLess(source.index('"abenext_engage.install_setup.ensure_ready"'),source.index('archive.unlink()'))
    def test_no_web_key_bootstrap(self):
        self.assertNotIn("@frappe.whitelist",(ROOT/"abenext_engage/install_setup.py").read_text())
