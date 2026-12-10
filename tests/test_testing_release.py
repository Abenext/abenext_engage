import ssl
import unittest
from abenext_engage.testing_matrix import milestones
from abenext_engage.e6_policy import ROUTES
from abenext_engage.http_smoke import run
from abenext_engage.sip_tls import approved_target,probe

class TestingRelease(unittest.TestCase):
    def test_release_version_alignment(self):
        import ast
        import re
        from pathlib import Path
        from abenext_engage import __version__
        root=Path(__file__).resolve().parents[1]
        for file in ("release/build.py","release/install.py"):
            tree=ast.parse((root/file).read_text())
            values=[ast.literal_eval(node.value) for node in tree.body
                    if isinstance(node,ast.Assign)
                    and any(isinstance(target,ast.Name) and target.id=="VERSION"
                            for target in node.targets)]
            self.assertEqual(values,[__version__],file)
        metadata=(root/"pyproject.toml").read_text()
        self.assertEqual(re.findall(r'(?m)^version\s*=\s*"([^"]+)"',metadata),[__version__])

    def test_gui_version_alignment(self):
        import re
        from pathlib import Path
        from abenext_engage import __version__
        root=Path(__file__).resolve().parents[1]/"abenext_engage"
        source=(root/"public/gui_check.js").read_text()
        self.assertEqual(re.findall(r'const version="([^"]+)"',source),[__version__])
        template=(root/"templates/engage/workspace.html").read_text()
        self.assertEqual(re.findall(r'gui_check\.js\?v=([^&"]+)',template),[__version__])

    def test_update_release_policy_and_asset_identity(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from abenext_engage.e6_policy import release_summary, asset_revision
        release={"tag_name":"v0.1.143","draft":False,"prerelease":False}
        self.assertEqual(release_summary(release,"0.1.142")["state"],"update_available")
        self.assertFalse(release_summary(release,"0.1.142")["automatic_install"])
        self.assertEqual(release_summary(release,"0.1.144")["state"],"development_ahead")
        for bad in ({"draft":True},{"prerelease":True},{"tag_name":"main"},{"tag_name":"v0.1.143-beta"}):
            with self.assertRaises(ValueError):
                release_summary({**release,**bad},"0.1.142")
        with TemporaryDirectory() as temp:
            p=Path(temp)/"app.js"
            p.write_text("first")
            first=asset_revision(temp)
            self.assertEqual(first,asset_revision(temp))
            p.write_text("changed content")
            self.assertNotEqual(first,asset_revision(temp))

    def test_voice_studio_simplified_workflow(self):
        from pathlib import Path
        root=Path(__file__).resolve().parents[1]/"abenext_engage"
        template=(root/"templates/engage/workspace.html").read_text()
        for control in ("studio-common-test","studio-gui-check","studio-speech-lab","live-step-1","live-step-3"):
            self.assertIn('id="'+control+'" data-studio-technical hidden',template)
        for control in ("studio-agent","studio-local-mic","studio-turn","live-step-2","live-step-4"):
            self.assertIn('id="'+control+'"',template)
        import re
        workflow=template.split('id="voice-workflow"',1)[1].split('id="studio-diagnostics"',1)[0]
        self.assertEqual(re.findall(r'data-voice-step="(\d+)"',workflow),["1","2","3","4","5"])
        self.assertEqual(len(re.findall(r'<details[^>]*\sopen>',workflow)),1)
        self.assertIn('id="studio-diagnostics" hidden style="display:none"',template)
        self.assertIn('/engage_studio?diagnostics=1#live-license-panel',template)
        gui=(root/"public/gui_check.js").read_text()
        self.assertIn('DOMContentLoaded",runChecks',gui)
        self.assertIn('!interacted',gui)
        phone=(root/"public/live_phone.js").read_text()
        self.assertIn('if(agent.value&&!busy)check.click()',phone)
        self.assertIn('confirmation:"SAVE_LIVE_CONFIGURATION_DRAFT"',phone)

    def test_inventory(self):
        rows=milestones()
        self.assertEqual([r["number"] for r in rows],list(range(1,13)))
        self.assertTrue(all(not r["accepted"] for r in rows))
        self.assertTrue(all(r["route"] in dict(ROUTES) for r in rows))
    def test_real_loopback_http(self):
        self.assertEqual(run(),{"channels":4,"widget":True,"replay":True,"invalid_auth_rejected":True,"external_dispatches":0})
    def test_tls_approval_and_fail_closed(self):
        name="abcdefghij"
        row={"method":"SIP Trunk","transport":"TLS","host":"sip.example.test","port":5061}
        item={"host":"sip.example.test","port":5061,"ip":"8.8.8.8"}
        self.assertEqual(approved_target(name,row,{name:item}),("sip.example.test",5061,"8.8.8.8"))
        for ip in ("127.0.0.1","10.0.0.1","169.254.169.254","224.0.0.1","::1","192.0.2.1"):
            with self.assertRaises(ValueError):approved_target(name,row,{name:{**item,"ip":ip}})
        with self.assertRaises(ValueError):approved_target(name,row,{name:{**item,"port":5062}})
        with self.assertRaises(ValueError):approved_target(name,row,{})
        def fake(address,timeout):
            self.assertEqual(address,("8.8.8.8",5061))
            self.assertEqual(timeout,5)
            raise OSError("fictional failure")
        self.assertFalse(probe(approved_target(name,row,{name:item}),connector=fake)["verified"])
        ctx=ssl._create_unverified_context()
        with self.assertRaises(ValueError):probe(approved_target(name,row,{name:item}),connector=fake,context=ctx)
