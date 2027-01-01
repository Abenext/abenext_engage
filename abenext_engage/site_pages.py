"""The owner's own public website as knowledge: read the pages, cut them into passages, find the right one.

No Frappe and no records here. Only https pages of the listed websites are read. The certificate must
belong to the name, so an address that leads to an internal service is refused by TLS itself.
"""
import json
import math
import re
import ssl
import time
import urllib.error
import urllib.request
from collections import Counter
from html.parser import HTMLParser
from urllib.parse import quote,unquote,urljoin,urlsplit

FILE="engage-site-pages.json"
MAX_PAGES=250
MAX_BYTES=2_000_000
MAX_TEXT=3_000_000
PASSAGE=1100
PRIVATE=re.compile(r"^/(?:login|logout|signup|checkout|cart|basket|account|my-account|portal|me|app|desk|api|admin|wp-admin|wp-login|wp-json|assets|files|private|search|feed|unsubscribe)(?:/|$|\.)",re.I)
BINARY=re.compile(r"\.(?:pdf|jpe?g|png|gif|webp|svg|ico|css|js|json|xml|zip|gz|mp[34]|woff2?|docx?|xlsx?|pptx?)$",re.I)
SKIP={"script","style","noscript","svg","template","iframe","select","button","nav","header","footer","form","video","audio","canvas"}
BLOCK={"p","div","li","ul","ol","section","article","tr","table","br","dt","dd","dl","blockquote","pre","figure","details","summary","main"}
# Demonstrations name themselves for screen readers; their figures must not become facts.
SAMPLE=re.compile(r"\b(?:sample|demonstration|demo|dummy|example)\b.{0,40}\b(?:data|screens?)\b",re.I)
VOID={"br","img","hr","input","meta","link","source","wbr","area","base","col","embed","param","track"}


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title="";self.description="";self.links=[];self.noindex=False
        self.parts=[];self.main=None # parts inside <main>, once there is one
        self.skip=[];self.head=None;self.heading=None;self.inmain=0;self.anchor=0;self.closed=False

    def put(self,kind,text):
        (self.main if self.inmain else self.parts).append((kind,text))

    def handle_starttag(self,tag,attrs):
        a=dict(attrs);closed,self.closed=self.closed,False
        if tag=="a" and a.get("href"):self.links.append(a["href"])
        if tag=="meta":
            name=(a.get("name") or "").lower()
            if name=="description":self.description=(a.get("content") or "").strip()
            if name=="robots" and "noindex" in (a.get("content") or "").lower():self.noindex=True
        if tag in VOID:
            if tag=="br" and not self.skip:self.put("t","\n")
            return
        if self.skip:
            self.skip.append(tag);return
        # A page's own <header> inside <main> often holds its title, so it is kept there.
        if (tag in SKIP and not (tag in ("header","form") and self.inmain)) or a.get("aria-hidden")=="true" or "hidden" in a or a.get("role")=="img" or "data-engage-skip" in a or SAMPLE.search(a.get("aria-label") or ""):
            self.skip.append(tag);return
        if closed: # two labels side by side are two words
            if self.heading is not None:self.heading+=" "
            else:self.put("t"," ")
        if tag=="a":self.anchor+=1
        if tag=="title":self.head=""
        if tag=="main":
            self.inmain+=1
            if self.main is None:self.main=[]
        if re.fullmatch(r"h[1-4]",tag):self.heading=""
        elif tag in BLOCK:self.put("t","\n")
        elif tag in ("td","th"):self.put("t"," | ")

    def handle_endtag(self,tag):
        self.closed=True
        if self.skip:
            if tag in self.skip:
                while self.skip and self.skip.pop()!=tag:pass
            return
        if tag=="title" and self.head is not None:self.title=self.title or " ".join(self.head.split());self.head=None
        if re.fullmatch(r"h[1-4]",tag) and self.heading is not None:self.put("h"," ".join(self.heading.split()));self.heading=None
        elif tag in BLOCK:self.put("t","\n")
        if tag=="main" and self.inmain:self.inmain-=1
        if tag=="a" and self.anchor:self.anchor-=1

    def handle_data(self,data):
        if self.skip:return
        if data.strip():self.closed=False
        if self.head is not None:self.head+=data
        elif self.heading is not None:self.heading+=data+" "
        else:self.put("a" if self.anchor else "t",data)


def read(html):
    """Title, description, links and [[heading, text], ...] of one page."""
    page=Page();page.feed(html);page.close()
    parts=page.main if page.main else page.parts
    sections=[["","",0]] # heading, text, how much of it is link text
    for kind,text in parts:
        if kind=="h":
            if text:sections.append([text[:200],"",0])
        else:
            sections[-1][1]+=text
            if kind=="a":sections[-1][2]+=len(text.strip())
    clean=[]
    for heading,text,linked in sections:
        size=len("".join(text.split()));text="\n".join(filter(None,(" ".join(line.split()).strip(" |") for line in text.replace("\x00","").split("\n"))))
        if heading or text:clean.append([heading,text,bool(size) and linked>size*.7])
    return {"title":page.title[:200],"description":page.description[:400],"links":page.links,"noindex":page.noindex,"sections":clean}


def passages(page):
    """[heading, text, only links?] pieces of up to a minute's reading."""
    out=[];head="";text="";links=False
    def close():
        nonlocal text
        if text.strip():out.append([head[:200],text.strip(),links])
        text=""
    for heading,body,only in page["sections"]:
        # A heading without text introduces the next one; short sections stay together.
        if len(text)+len(heading)+len(body)>PASSAGE or (text and only!=links):close()
        if not text:head=heading or head;links=only
        elif heading:text+="\n"+heading+":"
        for line in body.split("\n"):
            while len(line)>PASSAGE:
                cut=line.rfind(" ",0,PASSAGE)
                cut=cut if cut>200 else PASSAGE
                close();text=line[:cut];close();line=line[cut:].strip()
            if len(text)+len(line)>PASSAGE:close()
            text+="\n"+line
    close()
    return out


def address(link,hosts,base=None):
    """One clean https address on a listed website, or None."""
    try:
        part=urlsplit(urljoin(base,link.strip()) if base else link.strip())
        host=(part.hostname or "").lower();port=part.port
    except ValueError:return None
    if part.scheme!="https" or port not in (None,443) or part.username or host.removeprefix("www.") not in hosts:return None
    path=quote(unquote(part.path or "/"),safe="/:@!$&'()*+,;=~-._%") or "/"
    if PRIVATE.match(path) or BINARY.search(path) or len(path)>300:return None
    return "https://"+host+(path.rstrip("/") or "/")


class Listed(urllib.request.HTTPRedirectHandler):
    def __init__(self,hosts):self.hosts=hosts
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if not address(newurl,self.hosts) and not newurl.endswith(".xml"):return None
        if urlsplit(newurl).scheme!="https" or (urlsplit(newurl).hostname or "").lower().removeprefix("www.") not in self.hosts:return None
        return super().redirect_request(req,fp,code,msg,headers,newurl)


def fetcher(hosts):
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),Listed(hosts),urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    def get(url):
        request=urllib.request.Request(url,headers={"User-Agent":"AbenextEngage/1 (reads its owner's website)","Accept":"text/html,application/xml;q=0.9","Accept-Encoding":"identity"})
        with opener.open(request,timeout=15) as response:
            raw=response.read(MAX_BYTES+1)
            if len(raw)>MAX_BYTES:raise ValueError("Page too large")
            return response.headers.get_content_type(),raw.decode(response.headers.get_content_charset() or "utf-8","replace"),response.geturl()
    return get


def crawl(sites,get=None,progress=None,clock=time.monotonic,pause=0.05,seconds=420):
    """Every page in the sitemap first, then the links found on the pages."""
    hosts=set(sites);get=get or fetcher(hosts);end=clock()+seconds
    queue=[];seen=set()
    def add(link,base=None):
        url=address(link,hosts,base)
        name=url and url.replace("://www.","://",1)
        if name and name not in seen and len(seen)<MAX_PAGES*3:seen.add(name);queue.append(url)
    for site in sites:
        add("https://"+site+"/")
        maps=["https://"+site+"/sitemap.xml"]
        for _ in range(12):
            if not maps:break
            try:xml=get(maps.pop(0))[1]
            except Exception:break
            for link in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>",xml):
                link=link.replace("&amp;","&")
                if link.endswith(".xml") and urlsplit(link).scheme=="https" and (urlsplit(link).hostname or "").removeprefix("www.") in hosts:maps.append(link)
                else:add(link)
    found=[];size=0;failed=0;texts=set();reach={}
    while queue and len(found)<MAX_PAGES and size<MAX_TEXT and clock()<end:
        url=queue.pop(0)
        try:
            kind,html,final=get(url)
            final=address(final,hosts)
            if kind not in ("text/html","application/xhtml+xml") or not final:continue
            page=read(html)
        except Exception:
            failed+=1
            if failed>40 and not found:break
            continue
        for link in page["links"]:
            # The email and phone usually stand in the footer, which is left out of the text.
            way=re.fullmatch(r"(?:mailto|tel):([^?\s]{3,120})",link.strip(),re.I)
            if way:reach[unquote(way.group(1))]=1
            else:add(link,final)
        if page["noindex"]:continue
        pieces=passages(page);whole=json.dumps(pieces)
        if not pieces or whole in texts:continue
        texts.add(whole);size+=len(whole)
        found.append({"url":final,"title":page["title"],"description":page["description"],"passages":pieces})
        if progress:progress(len(found),len(found)+len(queue))
        if pause:time.sleep(pause)
    if found:found[0]["contacts"]=list(reach)[:12]
    return found


def words(text):
    """Simple word forms, so that 'prices' finds 'price' and 'invoicing' finds 'invoice'."""
    out=[]
    for word in re.findall(r"[^\W_]+",text.casefold()):
        if word.isascii() and len(word)>4:
            for end,put in (("ies","y"),("ing",""),("es",""),("ed",""),("s",""),("e","")):
                if word.endswith(end):word=word[:-len(end)]+put;break
        out.append(word)
    return out


COMMON=set(words("a an and are as at be by can do does for from has have how i in is it me my of on or our please tell that the their there this to us was we what when where which who will with you your about"))


class Index:
    def __init__(self,pages):
        self.pages=pages;self.rows=[];self.spread=Counter();self.names=[set(words(p["title"])) for p in pages]
        for number,page in enumerate(pages):
            name=page["title"]+" "+urlsplit(page["url"]).path.replace("/"," ").replace("-"," ")
            path=urlsplit(page["url"]).path
            # A product page says it better than a manual; a list of links says little.
            weight=.8 if re.match(r"/(?:help|docs?|blog|news|releases?|tag|category)\b",path) else 1.2 if path.count("/")<=2 else 1
            for head,text,only in page["passages"]:
                bag=Counter(words(text))
                for word in words(head):bag[word]+=2
                for word in words(name):bag[word]+=2
                self.rows.append((number,head,text,bag,sum(bag.values()),weight*(.4 if only else 1)*(.6 if len(text)<150 else 1)));self.spread.update(bag.keys())
        self.mean=(sum(r[4] for r in self.rows)/len(self.rows)) if self.rows else 1

    def find(self,query,most=6,characters=6000):
        """BM25: rare words count more, and no passage wins by length alone."""
        asked=[w for w in dict.fromkeys(words(query[:400])) if w not in COMMON][:24]
        named=[self.names[n].intersection(asked) for n in range(len(self.pages))];scores=[]
        for row in self.rows:
            value=0
            for word in asked:
                n=row[3].get(word)
                if n:value+=math.log(1+(len(self.rows)-self.spread[word]+.5)/(self.spread[word]+.5))*n*2.2/(n+1.2*(.25+.75*row[4]/self.mean))
            # A page named after the question comes first.
            if value:scores.append((value*row[5]*(1+1.5*len(named[row[0]])/len(asked)),row))
        scores.sort(key=lambda x:-x[0])
        out=[];left=characters;used=Counter()
        for value,(number,head,text,_,_,_) in scores:
            if len(out)>=most or value<scores[0][0]*.25:break
            if used[number]>=3 or left<300:continue
            used[number]+=1;page=self.pages[number];text=text[:left];left-=len(text)
            out.append({"page":page["title"],"url":page["url"],"heading":head,"text":text})
        return out

    def overview(self,characters=12000):
        """What the AI knows before any question: the main pages in full, then a list of the others."""
        def depth(page):
            path=urlsplit(page["url"]).path.strip("/")
            return (0 if not path else 1 if re.search(r"about|contact",path) else 2+path.count("/"),len(path))
        ordered=sorted(self.pages,key=depth)
        ways=[w for p in self.pages for w in p.get("contacts") or []]
        text="Contact details on the website: "+", ".join(ways)+"\n" if ways else ""
        for page in ordered[:3]:
            if depth(page)[0]<2:text+="\n# "+page["title"]+"\n"+"\n".join(h+": "+t if h else t for h,t,only in page["passages"] if not only)[:characters//5]+"\n"
        text+="\nPages of the website:\n"
        for page in ordered:
            line="- "+page["title"]+(": "+page["description"] if page["description"] else "")+"\n"
            if len(text)+len(line)>characters:break
            text+=line
        return text.strip()
