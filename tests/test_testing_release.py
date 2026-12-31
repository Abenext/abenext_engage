import ssl
import unittest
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

    def test_voice_studio_steps_run_in_order(self):
        import re
        from pathlib import Path
        root=Path(__file__).resolve().parents[1]/"abenext_engage"
        template=(root/"templates/engage/workspace.html").read_text()
        workflow=template.split('id="voice-workflow"',1)[1].split('id="studio-gui-check"',1)[0]
        numbers=[str(n) for n in range(1,9)]
        self.assertEqual(re.findall(r'data-voice-step="(\d+)"',workflow),numbers)
        self.assertEqual(re.findall(r'engage-process-marker" aria-hidden="true">(\d+)<',workflow),numbers)
        self.assertEqual(re.findall(r'<details class="engage-process-step" id="([^"]+)"',workflow),
            ["voice-step-agent","voice-step-mic","voice-step-voice","voice-step-preview","live-step-1","live-step-2","live-step-3","live-step-4"])
        self.assertEqual(len(re.findall(r'<details[^>]*\sopen>',workflow)),1)
        for gone in ("studio-speech-lab","turn-rtp-test","studio-diagnostics"):
            self.assertNotIn(gone,template)
        self.assertIn('/engage_licensing#live-license-panel',template)
        phone=(root/"public/live_phone.js").read_text()
        self.assertIn('if(agent.value&&!busy)check.click()',phone)
        self.assertNotIn('marker").textContent',phone)
        self.assertIn('confirmation:"SAVE_LIVE_CONFIGURATION_DRAFT"',phone)

    def test_no_test_material_on_screens(self):
        from pathlib import Path
        root=Path(__file__).resolve().parents[1]/"abenext_engage"
        template=(root/"templates/engage/workspace.html").read_text().lower()
        for word in ("fictional","synthetic","simulat","isolated","rehears","bench --site"):
            self.assertNotIn(word,template)
        for path in (root/"public").glob("*.js"):
            source=path.read_text().lower()
            for word in ("synthetic","simulat","rehears"):
                self.assertNotIn(word,source,path.name)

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
