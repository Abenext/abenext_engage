import json
import unittest
from abenext_engage import site_pages as pages
from abenext_engage.gemini_chat import ask
from abenext_engage.gemini_site_call import NEWEST,choices,functions,prepare


def html(title,body,head=""):
    return "<html><head><title>"+title+"</title>"+head+"</head><body><nav><a href='/a'>Menu</a></nav><main>"+body+"</main><footer><a href='mailto:hi@shop.example'>hi</a></footer></body></html>"


SITE={"https://shop.example/":html("Shop","<h1>Shop</h1><p>We sell <b>lamps</b><em>New</em> and chairs for homes and offices.</p><a href='/prices?x=1#y'>Prices</a><a href='https://other.example/x'>x</a><a href='/login'>in</a><a href='/file.pdf'>f</a>"),
 "https://shop.example/prices":html("Prices","<h2>Lamp prices</h2><p>A desk lamp costs PKR 2,500 with delivery in Karachi.</p><div aria-label='Demonstration with sample data'>PKR 999</div><h2>Refunds</h2><p>Return it within 14 days.</p>"),
 "https://shop.example/hidden":html("Hidden","<p>secret</p>","<meta name='robots' content='noindex'>")}


def get(url):
    if url.endswith("sitemap.xml"):return "application/xml","<urlset><loc>https://shop.example/hidden</loc><loc>https://evil.example/</loc><loc>http://shop.example/plain</loc></urlset>",url
    return "text/html",SITE[url],url


class SitePagesTest(unittest.TestCase):
    def setUp(self):
        self.asked=[]
        def watched(url):self.asked.append(url);return get(url)
        self.found=pages.crawl(["shop.example"],get=watched,pause=0)

    def test_only_public_pages_of_the_listed_site(self):
        self.assertEqual([p["url"] for p in self.found],["https://shop.example/","https://shop.example/prices"])
        self.assertTrue(all(u.startswith("https://shop.example/") for u in self.asked))
        text=json.dumps(self.found)
        for word in ("secret","PKR 999","Menu"):self.assertNotIn(word,text)
        self.assertIn("lamps New",text);self.assertEqual(self.found[0]["contacts"],["hi@shop.example"])

    def test_addresses(self):
        for bad in ("http://shop.example/","https://shop.example:8443/","https://u@shop.example/","https://shop.example.evil/","https://127.0.0.1/","javascript:alert(1)","https://shop.example/api/method/x","https://shop.example/a.zip","https://[bad"):
            self.assertIsNone(pages.address(bad,{"shop.example"}),bad)
        self.assertEqual(pages.address("/a/?b=1#c",{"shop.example"},"https://www.shop.example/x"),"https://www.shop.example/a")

    def test_search_and_overview(self):
        index=pages.Index(self.found)
        self.assertEqual(index.find("price of a lamp")[0]["url"],"https://shop.example/prices")
        self.assertEqual(index.find("the is of"),[]);self.assertEqual(index.find("zebra"),[])
        self.assertIn("hi@shop.example",index.overview());self.assertLessEqual(len(index.overview(900)),1200)
        self.assertEqual(pages.Index([]).find("x"),[])

    def test_functions_follow_the_model(self):
        self.assertEqual([m for m,web in choices("gemini-3.8-live")],[*NEWEST,"gemini-3.8-live"])
        online=choices("gemini-3.8-live",True);self.assertEqual(online,[(NEWEST[0],True),(NEWEST[1],True),(NEWEST[1],False),("gemini-3.8-live",False)])
        self.assertEqual(prepare("gemini-4-live","Kore","x",True,web=True)["tools"][0],{"googleSearch":{}})
        self.assertEqual(functions("gemini-live-1",True,True)[0]["behavior"],"BLOCKING")
        self.assertNotIn("behavior",functions("gemini-3.1-flash-live-preview",True,True)[0])
        self.assertNotIn("tools",prepare("gemini-live-1","Kore","x"));self.assertEqual(len(prepare("gemini-live-1","Kore","x",True,True)["tools"][0]["functionDeclarations"]),2)

    def test_chat_searches_then_answers(self):
        sent=[]
        class Reply:
            def __init__(s,d):s.d=d
            def __enter__(s):return s
            def __exit__(s,*a):pass
            def read(s,n):return json.dumps(s.d).encode()
        class Opener:
            def open(s,request,timeout):
                body=json.loads(request.data);sent.append(body);use={"promptTokenCount":5,"candidatesTokenCount":1,"totalTokenCount":6}
                part={"text":"PKR 2,500"} if body["toolConfig"]["functionCallingConfig"]["mode"]=="NONE" or len(sent)==2 else {"functionCall":{"name":"company_information","args":{"query":"lamp price"}},"thoughtSignature":"abc"}
                return Reply({"candidates":[{"finishReason":"STOP","content":{"role":"model","parts":[part]}}],"usageMetadata":use})
        r=ask("AIza"+"x"*35,"rules",[("user","Lamp kitne ka hai?")],Opener(),search=pages.Index(self.found).find)
        self.assertEqual((r["answer"],r["usage"]),("PKR 2,500",{"input_tokens":10,"output_tokens":2}))
        self.assertEqual(sent[1]["contents"][1]["parts"][0]["thoughtSignature"],"abc")
        self.assertIn("2,500",json.dumps(sent[1]["contents"][2]))


    def test_google_search_and_without_it(self):
        import urllib.error
        seen=[]
        class Opener:
            def open(s,request,timeout):
                body=json.loads(request.data);seen.append(body)
                if s.free and "googleSearch" in json.dumps(body):raise urllib.error.HTTPError(request.full_url,400,"not available",{},None)
                class R:
                    def __enter__(r):return r
                    def __exit__(r,*a):pass
                    def read(r,n):return json.dumps({"candidates":[{"finishReason":"STOP","groundingMetadata":{"webSearchQueries":["usd rate","usd rate"]},"content":{"parts":[{"text":"Hi"}]}}]}).encode()
                return R()
        o=Opener();o.free=False;find=pages.Index(self.found).find
        self.assertEqual(ask("AIza"+"x"*35,"rules",[("user","dollar?")],o,search=find,web=True)["looked"],["usd rate"])
        self.assertEqual(seen[0]["toolConfig"],{"includeServerSideToolInvocations":True,"functionCallingConfig":{"mode":"VALIDATED"}})
        self.assertEqual(ask("AIza"+"x"*35,"rules",[("user","hi")],o,quality="saver")["model"],"gemini-3.5-flash-lite")
        o.free=True;seen.clear();self.assertEqual(ask("AIza"+"x"*35,"rules",[("user","dollar?")],o,search=find,web=True)["model"],"gemini-3.8-flash")
        self.assertEqual(len(seen),2);self.assertEqual(seen[1]["toolConfig"]["functionCallingConfig"]["mode"],"AUTO")

    def test_chat_goes_to_the_next_model(self):
        import urllib.error
        seen=[]
        class Opener:
            def open(s,request,timeout):
                body=json.loads(request.data);seen.append((request.full_url.split("/models/")[1],body["generationConfig"]))
                if len(seen)==1:raise urllib.error.HTTPError(request.full_url,429,"limit",{},None)
                class R:
                    def __enter__(r):return r
                    def __exit__(r,*a):pass
                    def read(r,n):return json.dumps({"candidates":[{"finishReason":"STOP","content":{"parts":[{"text":"Hi"}]}}]}).encode()
                return R()
        self.assertEqual(ask("AIza"+"x"*35,"rules",[("user","hi")],Opener())["model"],"gemini-3.5-flash-lite")
        self.assertEqual([x[0] for x in seen],["gemini-3.8-flash:generateContent","gemini-3.5-flash-lite:generateContent"])
        self.assertTrue(all("temperature" not in x[1] for x in seen));self.assertNotIn("thinkingConfig",seen[1][1])


if __name__=="__main__":unittest.main()
