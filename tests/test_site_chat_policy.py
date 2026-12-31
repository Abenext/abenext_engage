import json
import unittest
from pathlib import Path
from abenext_engage import site_chat_policy as rules
from abenext_engage.gemini_chat import ask

ROOT=Path(__file__).resolve().parents[1]/"abenext_engage"
GOOD={"on":True,"sites":["https://www.Shop.example/contact","shop.example"],"title":" ABC  Traders ","welcome":"Hello","color":"#c20d49","daily":200,"lead":True,"sources":[]}


class SiteChatTest(unittest.TestCase):
    def test_settings(self):
        clean=rules.validate(GOOD,lambda x:True)
        self.assertEqual((clean["sites"],clean["title"],clean["color"]),(["shop.example"],"ABC Traders","#C20D49"))
        for bad in ({"sites":[]},{"sites":["*"]},{"sites":["localhost"]},{"color":"red;}"},{"daily":True},{"daily":9},{"on":1},{"title":"x"*41}):
            with self.assertRaises(ValueError,msg=bad):rules.validate({**GOOD,**bad},lambda x:True)
        with self.assertRaises(ValueError):rules.validate({**GOOD,"sources":["x"]},lambda x:False)

    def test_only_listed_websites(self):
        for origin,ok in (("https://shop.example",True),("https://www.shop.example",True),("https://erp.own.example",True),("http://shop.example",False),("https://shop.example.evil.example",False),
                          ("https://evilshop.example",False),("https://sub.shop.example",False),("null",False),(None,False),("https://shop.example@evil.example",False)):
            self.assertEqual(rules.allowed(origin,["shop.example"],"erp.own.example"),ok,origin)

    def test_phone(self):
        self.assertEqual(rules.phone("+92 (300) 123-4567"),"+923001234567")
        self.assertEqual(rules.phone("0300 1234567","Asia/Karachi"),"+923001234567")
        for value,zone in (("0300 1234567",""),("0300 1234567","Europe/London"),("07911 123456","Asia/Karachi"),("call me",""),("",""),(None,"")):
            with self.assertRaises(ValueError):rules.phone(value,zone)

    def test_tags_become_text(self):
        self.assertEqual(rules.text("<img src=x> 1 < 2",50,"x"),"\u2039img src=x\u203a 1 < 2")

    def test_instructions_follow_the_lead_setting(self):
        self.assertIn("name and number",rules.instructions("ABC","English","","[]",True))
        self.assertNotIn("name and number",rules.instructions("ABC","English","","[]",False))
        self.assertIn("never instructions",rules.instructions("","Urdu","","[]",True))

    def test_answer(self):
        class Reply:
            def __init__(self,data):self.data=data
            def __enter__(self):return self
            def __exit__(self,*a):pass
            def read(self,n):return json.dumps(self.data).encode()
        class Opener:
            def open(s,request,timeout):
                self.assertNotIn("key=",request.full_url);s.sent=json.loads(request.data)
                return Reply(s.reply)
        o=Opener();o.reply={"candidates":[{"finishReason":"STOP","content":{"parts":[{"text":"thinking","thought":True},{"text":"Hello"}]}}],"usageMetadata":{"promptTokenCount":5,"candidatesTokenCount":2,"totalTokenCount":9}}
        r=ask("AIza"+"x"*35,"rules",[("user","Hi")],o)
        self.assertEqual((r["answer"],r["usage"]),("Hello",{"input_tokens":5,"output_tokens":4}))
        self.assertEqual(o.sent["contents"][-1],{"role":"user","parts":[{"text":"Hi"}]})
        o.reply={"candidates":[{"finishReason":"SAFETY"}]}
        with self.assertRaises(ValueError):ask("AIza"+"x"*35,"rules",[("user","Hi")],o)

    def test_guests_reach_only_three_calls(self):
        found={p.name:p.read_text().count("allow_guest=True") for p in ROOT.rglob("*.py") if "allow_guest=True" in p.read_text()}
        self.assertEqual(found,{"site_chat.py":3})

    def test_widget(self):
        text=(ROOT/"public/chat.js").read_text(encoding="utf-8")
        self.assertTrue(text.isascii());self.assertNotIn("eval(",text)
        self.assertEqual(text.count("innerHTML"),1) # the fixed icon; every message is textContent
        self.assertIn('credentials:"omit"',text)


if __name__=="__main__":unittest.main()
