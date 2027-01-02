"""Meeting requests: free times, never two things at once, and no promise by the AI."""
import datetime as dt
import json
import unittest
from abenext_engage import meeting_policy as m
from abenext_engage import business_policy,site_chat_policy
from abenext_engage.gemini_chat import ask
from abenext_engage.gemini_site_call import functions,prepare

K="Asia/Karachi";NOW=dt.datetime(2027,1,4,5,0,tzinfo=dt.timezone.utc) # Monday 10:00 in Karachi
at=lambda day,time,zone=K:m.start_of(day,time,zone)
GOOD={"about":"x","web":True,"learn":True}


class Meetings(unittest.TestCase):
    def test_a_time_is_free_only_when_nothing_else_stands_there(self):
        call=at("2027-01-05","15:00");busy=[(call,call+dt.timedelta(minutes=15))]
        see=lambda time,day="2027-01-05":m.check(at(day,time),30,NOW,K,(10,18),busy)
        self.assertEqual([see(t) for t in ("14:30","14:31","15:00","15:14","15:15")],["free","taken","taken","taken","free"])
        self.assertEqual([see("09:30"),see("17:30"),see("17:31"),see("12:00","2027-01-10")],["closed","free","closed","closed"])
        self.assertEqual([see("10:30","2027-01-04"),see("11:00","2027-01-04"),see("12:00","2027-04-05")],["past","free","far"])

    def test_free_times_are_offered_near_the_wish(self):
        wish=at("2027-01-05","15:00");found=m.nearest(wish,30,NOW,K,(10,18),[(wish,wish+dt.timedelta(minutes=15))])
        self.assertEqual([m.words(x,K) for x in found],["Tuesday, 5 January 2027, 2:00 PM (Karachi time)","Tuesday, 5 January 2027, 2:30 PM (Karachi time)","Tuesday, 5 January 2027, 3:30 PM (Karachi time)"])
        sunday=m.nearest(at("2027-01-10","12:00"),30,NOW,K,(10,18),[]);self.assertEqual(len(sunday),3);self.assertTrue(all(m.check(x,30,NOW,K,(10,18),[])=="free" for x in sunday))
        self.assertTrue(m.nearest(at("2026-12-01","12:00"),30,NOW,K,(10,18),[])[0]>NOW)

    def test_other_time_zones(self):
        start=at("2027-01-05","15:00","Asia/Dubai")
        self.assertEqual(m.both(start,K,"Asia/Dubai"),"Tuesday, 5 January 2027, 4:00 PM (Karachi time), that is Tuesday, 5 January 2027, 3:00 PM (Dubai time)")
        self.assertEqual(m.both(start,K,"Asia/Tashkent"),m.words(start,K))
        for bad in (("x","10:00",K),("2027-02-30","10:00",K),("2027-01-05","25:00",K),("2027-01-05","10:00","Moon/Base")):
            with self.assertRaises(ValueError):m.start_of(*bad)

    def test_settings_and_link(self):
        self.assertEqual({k:v for k,v in business_policy.validate(GOOD).items() if "meeting" in k},{"meetings":True,"meeting_email":"","meeting_minutes":30,"meeting_hours":"10-18"})
        for wrong in ({"meeting_hours":"18-10"},{"meeting_minutes":7},{"meeting_email":"x"},{"meetings":1}):
            with self.assertRaises(ValueError):business_policy.validate({**GOOD,**wrong})
        self.assertEqual(m.link("https://meet.google.com/abc-defg-hij"),"https://meet.google.com/abc-defg-hij")
        for bad in ("http://meet.google.com/a","javascript:alert(1)","https://a.b/\"x","https://u:p@a.b/"):
            with self.assertRaises(ValueError):m.link(bad)

    def test_the_ai_only_takes_a_request(self):
        for meet in (True,False):
            text=site_chat_policy.instructions("ABC","English","","[]",False,meet=meet)+site_chat_policy.call_instructions("ABC","English",True,"","[]",False,meet=meet)
            self.assertEqual("never say that the meeting is fixed, booked or confirmed" in text,meet);self.assertEqual("You cannot book, " in text,not meet)
        self.assertEqual([f["name"] for f in functions("gemini-live-1",False,False,True)],["meeting_request"])
        self.assertEqual(prepare("gemini-live-1","Kore","x",meet=True)["tools"][0]["functionDeclarations"][0]["behavior"],"BLOCKING")

    def test_the_chat_hears_the_answer_of_the_calendar(self):
        seen=[]
        class Opener:
            def open(self,request,timeout=None):
                import io
                body=json.loads(request.data);seen.append(body)
                part={"text":"Tuesday at 3 PM is free. Is that right?"} if len(seen)>1 else {"functionCall":{"name":"meeting_request","args":{"topic":"ERP","date":"2027-01-05","time":"15:00","confirmed":False}}}
                return io.BytesIO(json.dumps({"candidates":[{"finishReason":"STOP","content":{"role":"model","parts":[part]}}]}).encode())
        got=[];r=ask("AIza"+"x"*35,"rules",[("user","meeting kal 3 baje")],Opener(),meet=lambda a:got.append(a) or {"result":"free"})
        self.assertIn("Is that right",r["answer"]);self.assertEqual(got[0]["time"],"15:00")
        self.assertEqual(seen[1]["contents"][-1]["parts"][0]["functionResponse"]["response"],{"result":"free"})
        self.assertEqual([f["name"] for f in seen[0]["tools"][0]["functionDeclarations"]],["meeting_request"])

    def test_calendar_file(self):
        text=m.calendar("a@b",at("2027-01-05","15:00"),30,"Meeting; "+"\u0627"*60,"https://meet.google.com/x",NOW)
        self.assertIn("DTSTART:20270105T100000Z\r\nDTEND:20270105T103000Z",text);self.assertIn("Meeting\\; ",text)
        self.assertTrue(all(len(line.encode())<=75 for line in text.split("\r\n")));self.assertIn("\u0627"*60,text.replace("\r\n ",""))


if __name__=="__main__":unittest.main()
