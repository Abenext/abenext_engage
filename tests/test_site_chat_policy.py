import json
import unittest
from pathlib import Path
from abenext_engage import site_chat_policy as rules
from abenext_engage.gemini_chat import ask

ROOT=Path(__file__).resolve().parents[1]/"abenext_engage"
GOOD={"on":True,"sites":["https://www.Shop.example/contact","shop.example"],"title":" ABC  Traders ","welcome":"Hello","color":"#c20d49","daily":200,"lead":True,"sources":[],"voice":False,"voice_daily":30,"voice_minutes":3,"ask":True,"urdu":False,"quality":"saver","ball_style":"petals","ball_colors":["#ff1870","#8B3CFF","#00D2FF"]}


class SiteChatTest(unittest.TestCase):
    def test_settings(self):
        clean=rules.validate(GOOD,lambda x:True)
        self.assertEqual((clean["sites"],clean["title"],clean["color"]),(["shop.example"],"ABC Traders","#C20D49"))
        self.assertEqual((clean["ball_style"],clean["ball_colors"][0]),("petals","#FF1870"))
        for bad in ({"quality":"x"},{"ball_style":"x"},{"ball_style":None},{"ball_colors":["#FF1870"]},{"ball_colors":["#FF1870","#8B3CFF","red"]},{"ball_colors":"#FF1870"},{"sites":[]},{"sites":["*"]},{"sites":["localhost"]},{"color":"red;}"},{"daily":True},{"daily":9},{"on":1},{"voice":1},{"voice_daily":0},{"voice_minutes":10},{"on":False,"voice":True,"sites":[]},{"title":"x"*41}):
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

    def test_email(self):
        self.assertEqual(rules.email(" Ali.Khan@Example.com "),"ali.khan@example.com")
        for bad in ("","ali","a@b","a b@example.com","a@example.com,b@example.com","<a@example.com>","a@-x.com",None):
            with self.assertRaises(ValueError,msg=bad):rules.email(bad)

    def test_what_differs_comes_last(self):
        import datetime as dt
        for make in (lambda n,t:rules.instructions("ABC","English","own","[]",True,"site",n,True,now=t),lambda n,t:rules.call_instructions("ABC","English",False,"own","[]",True,"site",n,True,earlier=[(n,"x")],now=t)):
            one,two=make("Ali Khan",dt.datetime(2027,1,1,9)),make("Sara Noor",dt.datetime(2027,1,2,10))
            same=next(i for i,(a,b) in enumerate(zip(one,two)) if a!=b)
            self.assertGreater(same,one.index("site"));self.assertIn("Ali Khan",one[same:])

    def test_follows_the_visitors_language(self):
        chat=rules.instructions("ABC","English","","[]",True,only=True)
        call=rules.call_instructions("ABC","English",False,"","[]",True,only=True,earlier=[("How much is it?","Ask our team.")])
        for text in (chat,call):
            self.assertIn("whatever language it is",text);self.assertNotIn("only in English",text);self.assertNotIn("Speak only",text)
        self.assertIn("How much is it?",call);self.assertIn("Devanagari",chat)
        self.assertEqual([rules.urdu(x) for x in ("قیمت کیا ہے","كم السعر","price?",None)],[True,False,False,False])

    def test_known_visitor(self):
        text=rules.call_instructions("ABC","Urdu",True,"","[]",False,"",'Ali "x"')
        self.assertIn('"Ali \\"x\\""',text);self.assertIn("already has the visitor's name",text)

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

    def test_call_setup_is_locked_in_the_token(self):
        import datetime as dt
        from abenext_engage.gemini_site_call import prepare,ticket
        class Opener:
            def open(s,request,timeout):
                self.assertNotIn("key=",request.full_url);s.sent=json.loads(request.data)
                class R:
                    def __enter__(r):return r
                    def __exit__(r,*a):pass
                    def read(r,n):return json.dumps({"name":s.name}).encode()
                return R()
        o=Opener();o.name="auth_tokens/abcdef123456"
        setup=prepare("gemini-3.8-live","Charon",rules.call_instructions("ABC","Urdu",True,"","[]",True))
        r=ticket("AIza"+"x"*35,setup,180,o,dt.datetime(2027,1,1,tzinfo=dt.timezone.utc))
        self.assertEqual(r["token"],o.name)
        self.assertEqual((o.sent["uses"],o.sent["newSessionExpireTime"],o.sent["expireTime"]),(1,"2027-01-01T00:01:00Z","2027-01-01T00:03:30Z"))
        self.assertEqual(o.sent["bidiGenerateContentSetup"],setup);self.assertNotIn("fieldMask",o.sent);self.assertNotIn("tools",setup)
        for bad in ("","AIzaSecret",None):
            o.name=bad
            with self.assertRaises(ValueError):ticket("AIza"+"x"*35,setup,180,o)
        for model,voice,text in (("other","Kore","x"),("gemini-3.8-live","Other","x"),("gemini-3.8-live","Kore","")):
            with self.assertRaises(ValueError):prepare(model,voice,text)

    def test_call_words(self):
        self.assertIn("Speak only natural, everyday Pakistani Urdu",rules.call_instructions("","Urdu",True,"","[]",False))
        self.assertIn("Speak only English",rules.call_instructions("","English",False,"","[]",False))
        self.assertEqual(rules.call_lines([["Hi\n","<b>Hello</b>"],["",""]]),[["Hi","\u2039b\u203aHello\u2039/b\u203a"]])
        for bad in (None,[["a"]],[["a",1]],[["a","b"]]*61):
            with self.assertRaises(ValueError):rules.call_lines(bad)

    def test_guests_reach_only_seven_calls(self):
        found={p.name:p.read_text().count("allow_guest=True") for p in ROOT.rglob("*.py") if "allow_guest=True" in p.read_text()}
        self.assertEqual(found,{"site_chat.py":7})

    def test_widget(self):
        text=(ROOT/"public/chat.js").read_text(encoding="utf-8")
        self.assertTrue(text.isascii());self.assertNotIn("eval(",text)
        self.assertEqual(text.count("innerHTML"),2) # the two fixed icons; every message is textContent
        self.assertIn('credentials:"omit"',text)
        self.assertIn("adoptedStyleSheets",text) # websites such as Studio's forbid inline styles


if __name__=="__main__":unittest.main()
