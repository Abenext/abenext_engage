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

    def test_standard_install_provisions_runtime_and_key(self):
        import importlib.util
        import sys
        from contextlib import nullcontext
        from types import ModuleType, SimpleNamespace
        from unittest.mock import Mock, patch
        fake=ModuleType("frappe")
        fake.session=SimpleNamespace(user="Administrator")
        fake.local=SimpleNamespace(request=None,site="abenext.com")
        credentials=ModuleType("abenext_engage.provider_credentials")
        credentials.private_dir=Mock(return_value=Path("/private"))
        spec=importlib.util.spec_from_file_location("engage_install_hook_test",ROOT/"abenext_engage/install_setup.py")
        module=importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules,{"frappe":fake,"abenext_engage.provider_credentials":credentials}):
            spec.loader.exec_module(module)
            with patch.object(module,"_initialize") as encryption, patch.object(module,"_initialize_licence") as licence, patch.object(module,"_provision_runtime") as runtime, patch.object(module,"attempt_lock",return_value=nullcontext()), patch("abenext_engage.live_artifact_crypto.initialize") as artifact:
                module.before_install()
                encryption.assert_called_once_with()
                licence.assert_called_once_with()
                runtime.assert_called_once_with()
                artifact.assert_called_once_with(Path("/private"))
                fake.local.request=object()
                with self.assertRaises(RuntimeError):
                    module.before_install()
                self.assertEqual(runtime.call_count,1)
                fake.local.request=None
                fake.session.user="Guest"
                with self.assertRaises(RuntimeError):
                    module.before_install()
                self.assertEqual(artifact.call_count,1)

    def test_no_web_key_bootstrap(self):
        self.assertNotIn("@frappe.whitelist",(ROOT/"abenext_engage/install_setup.py").read_text())

    def test_media_plan_preparation_is_cli_only(self):
        source=(ROOT/"abenext_engage/install_setup.py").read_text()
        self.assertIn("def prepare_media(confirmation=None):",source)
        self.assertIn('if str(frappe.local.site).lower()!="abenext.com":',source)
        self.assertIn('existing_runtime_preserved',source)
        plan=(ROOT/"release/live_service_plan.py").read_text()
        self.assertIn("central_standby=True",plan)
        self.assertIn("os.replace(tmp,path)",plan)
        self.assertIn('"installed":False,"live_enabled":False',plan)
