"""Every list offers Delete, and the server decides what may go."""
import pathlib
import re
import unittest

APP=pathlib.Path(__file__).resolve().parents[1]/"abenext_engage"


class RecordDelete(unittest.TestCase):
    def test_server_is_guarded(self):
        text=(APP/"record_delete.py").read_text()
        body=text[text.index("def delete("):]
        self.assertIn('@frappe.whitelist(methods=["POST"])\ndef delete(',text)
        self.assertLess(body.index("require_admin()"),body.index("RUN[kind]"))
        self.assertLess(body.index("DELETE_RECORD"),body.index("RUN[kind]"))
        self.assertLess(body.index("with lock()"),body.index("RUN[kind]"))

    def test_every_kind_on_screen_is_known_to_the_server(self):
        text=(APP/"record_delete.py").read_text()
        for script in ("e2_workspace","e3_workspace","e4_workspace"):
            found=re.findall(r'EngageNotice\.deleteButton\((?:"(\w+)"|kind)',(APP/"public"/(script+".js")).read_text())
            self.assertTrue(found,script)
            for kind in filter(None,found):self.assertIn('"'+kind+'":',text)
        for kind in ("contacts","followups","reviews"):self.assertIn('"'+kind+'":',text)


if __name__=="__main__":unittest.main()
