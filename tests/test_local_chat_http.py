import io
import json
import tempfile
import unittest
import hashlib
import hmac
from pathlib import Path
from abenext_engage.local_chat_http import application
from abenext_engage.channel_rehearsal import fixture
from abenext_engage.channel_inbox import TEXT

class LocalChatHTTPTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.secret="fictional-test-secret-"+"x"*32
        self.app=application(Path(tmp.name),self.secret,8765)
    def request(self,path,body=None,**extra):
        raw=b"" if body is None else json.dumps(body).encode()
        env={"REMOTE_ADDR":"127.0.0.1","HTTP_HOST":"127.0.0.1:8765","PATH_INFO":path,"REQUEST_METHOD":"GET" if body is None else "POST","CONTENT_TYPE":"application/json","CONTENT_LENGTH":str(len(raw)),"wsgi.input":io.BytesIO(raw),**extra}
        result=[]
        output=b"".join(self.app(env,lambda status,headers:result.append(status)))
        return result[0],output
    def test_widget_and_replay(self):
        self.assertEqual(self.request("/")[0],"200 OK")
        body={"event_id":"TEST-123"}
        self.assertEqual(self.request("/widget",body)[0],"403 Forbidden")
        for duplicate in (False,True):
            code,raw=self.request("/widget",body,HTTP_ORIGIN="http://127.0.0.1:8765")
            self.assertEqual(code,"200 OK")
            self.assertEqual(json.loads(raw)["duplicate"],duplicate)
            self.assertEqual(json.loads(raw)["external_dispatches"],0)
    def test_callbacks_and_replay(self):
        for channel in ("whatsapp","messenger","instagram","telegram"):
            body=fixture(channel,TEXT)
            sig="sha256="+hmac.new(self.secret.encode(),json.dumps(body).encode(),hashlib.sha256).hexdigest()
            headers={"HTTP_X_HUB_SIGNATURE_256":sig,"HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN":self.secret}
            self.assertEqual(self.request("/callback/"+channel,body)[0],"400 Bad Request")
            for duplicate in (False,True):
                code,raw=self.request("/callback/"+channel,body,**headers)
                self.assertEqual(code,"200 OK")
                self.assertEqual(json.loads(raw)["duplicate"],duplicate)
    def test_host_and_real_payload_denied(self):
        self.assertEqual(self.request("/",HTTP_HOST="other.test")[0],"403 Forbidden")
        self.assertEqual(self.request("/",HTTP_X_FORWARDED_FOR="127.0.0.1")[0],"403 Forbidden")
        body=fixture("telegram","not a fixture")
        self.assertEqual(self.request("/callback/telegram",body,HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN=self.secret)[0],"400 Bad Request")
