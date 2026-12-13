"""Mocked deployment transaction tests; never execute sudo or carrier I/O."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import ExitStack

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "release"))
import deploy_media as d

SITE = "erp.example.com"
NGINX = "/etc/nginx/conf.d/frappe-bench.conf"
PROGRAM = "abenext-engage-live-erp-example-com"
DEST = "/etc/supervisor/conf.d/" + PROGRAM + ".conf"
ORIGINAL = "server { listen 443 ssl; server_name erp.example.com; }\n"


class DeploymentTests(unittest.TestCase):
    def scenario(self, existing=True, fail=False, apply=True):
        with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
            bench = Path(tmp)
            root = bench / "sites" / SITE
            root.mkdir(parents=True)
            (root / "site_config.json").write_text('{"abenext_engage_live_media_port":22968}')
            files = {NGINX: ORIGINAL}
            if existing:
                files[DEST] = "expected supervisor"
            actions = []
            def sudo(*args, data=None):
                a = tuple(map(str, args))
                actions.append(a)
                if a[0] == "readlink":
                    return NGINX
                if a == ("nginx", "-T"):
                    return "# configuration file " + NGINX + ":\n"
                if a[0] == "mktemp":
                    return "/var/backups/mock" if "-d" in a else "/etc/supervisor/conf.d/.engage-mock"
                if a[0] == "tee":
                    files[a[1]] = data
                if a[0] == "ln":
                    files[a[-1]] = files[a[-2]]
                if a[0] == "rm":
                    files.pop(a[-1], None)
                return ""
            def health(*args, **kwargs):
                if fail and kwargs.get("public"):
                    raise RuntimeError("mock HTTPS failure")
                return {"live_enabled": False}
            def replace(path, content):
                files[str(path)] = content
            mocks = {
                "sudo": sudo,
                "read_root": lambda path: files[str(path)],
                "exists_root": lambda path: str(path) in files,
                "replace_config": replace,
                "health": health,
                "plan": lambda *a, **k: {"program": PROGRAM, "supervisor": "expected supervisor"},
            }
            for name, impl in mocks.items():
                stack.enter_context(patch.object(d, name, side_effect=impl))
            stack.enter_context(patch.object(d.os, "geteuid", return_value=1000))
            stack.enter_context(patch.object(d.subprocess, "run"))
            stack.enter_context(patch("socket.socket"))
            if fail:
                with self.assertRaisesRegex(RuntimeError, "mock HTTPS failure"):
                    d.deploy(bench, SITE, apply=apply)
                self.assertEqual(files[NGINX], ORIGINAL)
                self.assertEqual(DEST in files, existing)
            else:
                report = d.deploy(bench, SITE, apply=apply)
                self.assertEqual(report["applied"], apply)
                if apply:
                    self.assertIn("/engage-live/media", files[NGINX])
                    self.assertEqual(files[DEST], "expected supervisor")
                else:
                    self.assertEqual(files[NGINX], ORIGINAL)
            if existing:
                self.assertNotIn(("supervisorctl", "update", PROGRAM), actions)
            if not apply:
                self.assertFalse(any(a[0] in ("mktemp", "systemctl", "supervisorctl") for a in actions))

    def test_existing_service_preserved(self):
        self.scenario()

    def test_new_service(self):
        self.scenario(existing=False)

    def test_existing_service_rollback(self):
        self.scenario(fail=True)

    def test_new_service_rollback(self):
        self.scenario(existing=False, fail=True)

    def test_read_only_plan(self):
        self.scenario(apply=False)


if __name__ == "__main__":
    unittest.main()
