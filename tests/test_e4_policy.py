import unittest
from abenext_engage.e4_policy import validate_knowledge, validate_query, reply


class E4Tests(unittest.TestCase):
    def source(self, **kw):
        return {"name":"abcdef0123","title":"Test FAQ","source_type":"FAQ","language":"English",
                "question":"When is the office open?","content":"Monday to Friday","status":"Ready for Preview",
                "modified":"2026-12-01 12:00:00", **kw}

    def test_exact_faq_and_source(self):
        response=reply("WHEN IS THE OFFICE OPEN", "English", [self.source()])
        self.assertEqual(response["answer"],"Monday to Friday")
        self.assertEqual(response["match_status"],"FAQ match")
        self.assertEqual(response["knowledge_source"],"abcdef0123")

    def test_urdu(self):
        source=self.source(language="Urdu",question="دفتر کب کھلتا ہے؟",content="پیر کو")
        self.assertEqual(reply("دفتر کب کھلتا ہے", "Urdu", [source])["answer"],"پیر کو")

    def test_review_and_language_gate(self):
        for source in (self.source(status="Draft"),self.source(status="Archived"),self.source(language="Urdu")):
            self.assertEqual(reply("When is the office open?","English",[source])["match_status"],"No match")

    def test_duplicate_faq(self):
        self.assertEqual(reply("When is the office open?","English",[self.source(),self.source(name="second1234")])["match_status"],"Ambiguous FAQ")

    def test_document_excerpt_is_literal(self):
        source=self.source(source_type="Document Text",content="Test opening hours are 9 am.\n\nOther text.")
        response=reply("opening hours","English",[source])
        self.assertEqual(response["answer"],"Test opening hours are 9 am.")
        self.assertEqual(response["match_status"],"Document excerpt")
        self.assertEqual(reply("missing topic","English",[source])["match_status"],"No match")

    def test_live_context_only_reviewed_and_language_scoped(self):
        from abenext_engage.e4_policy import live_context
        import json
        sources=[self.source(content="Approved answer"),
                 self.source(status="Draft",content="Do not send draft"),
                 self.source(status="Archived",content="Do not send archive"),
                 self.source(language="Urdu",content="اردو"),
                 self.source(language="English + Urdu",content="Both languages")]
        context=live_context(sources,"English")
        self.assertEqual({r["content"] for r in json.loads(context)},{"Approved answer","Both languages"})
        self.assertEqual(context,live_context(list(reversed(sources)),"English"))
        self.assertNotIn("abcdef0123",context)
        self.assertEqual(live_context([],"Urdu"),"[]")

    def test_live_context_overflow_fails_without_silent_omission(self):
        from abenext_engage.e4_policy import live_context
        with self.assertRaisesRegex(ValueError,"context capacity"):
            live_context([self.source(source_type="Document Text",content="a"*12000)]*2,"English")

    def test_company_and_software_sources_share_reviewed_retrieval(self):
        import json
        from abenext_engage.e4_policy import SOURCE_TYPES, live_context, reviewed_source
        for kind in SOURCE_TYPES:
            if kind == "FAQ":
                continue
            source=self.source(source_type=kind,content="Printer configuration requires a driver.")
            self.assertTrue(reviewed_source(source,"English"))
            self.assertEqual(reply("printer configuration","English",[source])["match_status"],"Document excerpt")
            self.assertEqual(json.loads(live_context([source],"English"))[0]["source_type"],kind)
            for status in ("Draft","Archived"):
                excluded={**source,"status":status}
                self.assertFalse(reviewed_source(excluded,"English"))
                self.assertEqual(live_context([excluded],"English"),"[]")

    def test_validation(self):
        record={k:v for k,v in self.source().items() if k not in ("name","modified")}
        self.assertEqual(validate_knowledge(record)["title"],"Test FAQ")
        with self.assertRaises(ValueError):
            validate_knowledge({**record,"content":"<script>"})
        with self.assertRaises(ValueError):
            validate_query("","English","Hello")
        self.assertEqual(validate_query("TEST-001","English","Hello")[2],"Hello")
        self.assertEqual(validate_query("REAL-001","English","Hello")[0],"REAL-001")
