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

    def test_validation(self):
        record={k:v for k,v in self.source().items() if k not in ("name","modified")}
        self.assertEqual(validate_knowledge(record)["title"],"Test FAQ")
        with self.assertRaises(ValueError):
            validate_knowledge({**record,"content":"<script>"})
        with self.assertRaises(ValueError):
            validate_query("REAL-001","English","Hello")
        self.assertEqual(validate_query("TEST-001","English","Hello")[2],"Hello")
