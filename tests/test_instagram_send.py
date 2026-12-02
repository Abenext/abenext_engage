import json
import unittest
from abenext_engage.channel_send import eligible,recipient_for,request_for,send_once,TEXT
from abenext_engage.instagram_binding import verified_page

class Response:
    status=200
    def __init__(self,data):self.data=data
    def __enter__(self):return self
    def __exit__(self,*args):return False
    def read(self,n):return json.dumps(self.data).encode()
class Opener:
    def __init__(self,*responses):self.responses=list(responses);self.requests=[]
    def open(self,request,timeout):
        self.requests.append(request)
        return Response(self.responses.pop(0))

class InstagramSendTests(unittest.TestCase):
    def setUp(self):
        self.profile={"channel":"instagram","account":"123","token":"fictional-page-token"}
        self.approved={"instagram":{"account":"123","recipient":"456","page_id":"789"}}
        self.binding={"id":"789","instagram_business_account":{"id":"123"}}
    def test_approval(self):
        self.assertEqual(eligible(1,self.approved),["instagram"])
        self.assertEqual(recipient_for("instagram",self.approved,"123"),"456")
        for change in ({}, {"account":"123","recipient":"456"}, {"account":"123","recipient":"456","page_id":"../bad"}, {"account":"123","recipient":"456","page_id":"123"}):
            self.assertEqual(eligible(1,{"instagram":change}),[])
    def test_verified_binding_then_post(self):
        o=Opener(self.binding,{"recipient_id":"456","message_id":"m_test"})
        self.assertTrue(send_once(self.profile,"456",o,page_id="789")["accepted"])
        self.assertEqual([r.get_method() for r in o.requests],["GET","POST"])
        self.assertTrue(o.requests[0].full_url.endswith("/me?fields=id,instagram_business_account"))
        self.assertTrue(o.requests[1].full_url.endswith("/789/messages"))
        self.assertEqual(json.loads(o.requests[1].data),{"recipient":{"id":"456"},"message":{"text":TEXT}})
        for request in o.requests:self.assertNotIn(self.profile["token"],request.full_url)
    def test_wrong_page_or_account_never_posts(self):
        for binding in ({"id":"777","instagram_business_account":{"id":"123"}},{"id":"789","instagram_business_account":{"id":"999"}},{"id":"789"},{"error":{"message":"private"}}):
            o=Opener(binding)
            self.assertFalse(send_once(self.profile,"456",o,page_id="789")["accepted"])
            self.assertEqual([r.get_method() for r in o.requests],["GET"])
        o=Opener()
        self.assertFalse(send_once(self.profile,"456",o)["accepted"])
        self.assertEqual(o.requests,[])
    def test_response_identity(self):
        o=Opener(self.binding,{"recipient_id":"999","message_id":"m_test"})
        self.assertFalse(send_once(self.profile,"456",o,page_id="789")["accepted"])
        self.assertEqual(len(o.requests),2)
