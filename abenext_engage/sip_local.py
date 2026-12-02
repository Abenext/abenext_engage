"""Closed fictional SIP signaling exercise; never a production UA or registrar.

Canonical generated messages only, IPv4 loopback UDP, one REGISTER challenge,
one dialog. No configured credentials, external SIP traffic or dialing.
"""
import hashlib
import hmac
import re
import secrets
import struct
import time
from abenext_engage.rtp_loopback import HOST,local_socket,describe,answer,agreed,receive
from abenext_engage.rtp_media import Packet,Playout,encode_pcm,decode_pcm

REALM="engage-local.invalid"
USER="fictional"
METHODS=("REGISTER","INVITE","ACK","BYE")
MAX_WIRE=4096

def sha(value):
    return hashlib.sha256(value.encode("ascii")).hexdigest()

def digest(password,nonce,method,uri,cnonce,nc="00000001"):
    if method!="REGISTER" or not re.fullmatch(r"[0-9a-f]{32}",nonce) or not re.fullmatch(r"[0-9a-f]{32}",cnonce) or nc!="00000001":
        raise ValueError("Unsupported fictional challenge")
    return sha(":".join((sha(USER+":"+REALM+":"+password),nonce,nc,cnonce,"auth",sha(method+":"+uri))))

def authorization(password,nonce,uri,cnonce):
    return ('Digest username="'+USER+'", realm="'+REALM+'", nonce="'+nonce+
            '", uri="'+uri+'", response="'+digest(password,nonce,"REGISTER",uri,cnonce)+
            '", algorithm=SHA-256, qop=auth, nc=00000001, cnonce="'+cnonce+'"')

def wire(start,headers,body=""):
    if not isinstance(body,str) or not body.isascii() or len(body)>1024:
        raise ValueError("Invalid fictional body")
    if any(not isinstance(v,str) or not v.isascii() or any(ord(c)<32 or ord(c)>126 for c in v) for v in [start,*headers.values()]):
        raise ValueError("Invalid SIP header")
    raw=(start+"\r\n"+"".join(k+": "+v+"\r\n" for k,v in headers.items())+"Content-Length: "+str(len(body))+"\r\n\r\n"+body).encode("ascii")
    if len(raw)>MAX_WIRE:
        raise ValueError("SIP message too large")
    return raw

def parse(raw):
    if not isinstance(raw,bytes) or not 0<len(raw)<=MAX_WIRE:
        raise ValueError("Invalid local SIP message")
    text=raw.decode("ascii")
    head,sep,body=text.partition("\r\n\r\n")
    if not sep:
        raise ValueError("Invalid SIP framing")
    start,*lines=head.split("\r\n")
    if not start or any(ord(c)<32 or ord(c)>126 for c in start):
        raise ValueError("Invalid start line")
    headers={}
    for line in lines:
        key,sep,value=line.partition(": ")
        if not sep or not re.fullmatch(r"[A-Za-z-]{1,40}",key) or key.lower() in headers or not value or any(ord(c)<32 or ord(c)>126 for c in value):
            raise ValueError("Invalid or repeated SIP header")
        headers[key.lower()]=value
    if headers.get("content-length")!=str(len(body)) or len(body)>1024:
        raise ValueError("SIP body length mismatch")
    return start,headers,body

def request(method,port,target,call_id,cseq,branch,body="",tag=None,auth=None):
    if method not in METHODS or not 1024<=port<=65535 or not 1024<=target<=65535 or not re.fullmatch(r"[0-9a-f]{32}",call_id) or not re.fullmatch(r"[0-9a-f]{32}",branch) or type(cseq) is not int or not 1<=cseq<=9:
        raise ValueError("Invalid local SIP request")
    uri="sip:"+HOST+":"+str(target) if method=="REGISTER" else "sip:fictional@"+HOST+":"+str(target)
    headers={"Via":f"SIP/2.0/UDP {HOST}:{port};branch=z9hG4bK{branch}","Max-Forwards":"1","From":f"<sip:{USER}@{HOST}>;tag=local-client","To":f"<sip:{USER}@{HOST}>"+(";tag="+tag if tag else ""),"Call-ID":call_id,"CSeq":f"{cseq} {method}","Contact":f"<sip:{USER}@{HOST}:{port}>"}
    if body:
        headers["Content-Type"]="application/sdp"
    if method=="REGISTER":
        headers["Expires"]="60"
    if auth:
        headers["Authorization"]=auth
    return wire(f"{method} {uri} SIP/2.0",headers,body)

def response(raw,code,reason,tag=None,body="",challenge=None):
    _,h,_=parse(raw)
    headers={k:h[k.lower()] for k in ("Via","From","To","Call-ID","CSeq")}
    if tag and ";tag=" not in headers["To"]:
        headers["To"]+=";tag="+tag
    if challenge:
        headers["WWW-Authenticate"]='Digest realm="'+REALM+'", nonce="'+challenge+'", algorithm=SHA-256, qop="auth"'
    if body:
        headers["Content-Type"]="application/sdp"
    return wire(f"SIP/2.0 {code} {reason}",headers,body)

class LocalDialog:
    """One peer, one registration challenge, one dialog; rejects replay instead of retransmitting."""
    def __init__(self,client_port,server_port,media_port,password):
        self.client_port,self.server_port,self.media_port=client_port,server_port,media_port
        self.password=password
        self.nonce=secrets.token_hex(16)
        self.stage="new"
        self.registration=None
        self.dialog=None
        self.offer=None
        self.answer=None
        self.tag="local-server"
        self.deadline=time.monotonic()+10
        self.branches=set()

    def handle(self,raw):
        if time.monotonic()>self.deadline or self.stage=="closed":
            raise ValueError("Local session expired or closed")
        start,h,body=parse(raw)
        method=start.split(" ",1)[0]
        if method not in METHODS:
            raise ValueError("Unsupported SIP method")
        seq=re.fullmatch(r"([1-9]) "+method,h.get("cseq",""))
        via=re.fullmatch(r"SIP/2\.0/UDP 127\.0\.0\.1:"+str(self.client_port)+r";branch=z9hG4bK([0-9a-f]{32})",h.get("via",""))
        if not seq or not via or via[1] in self.branches:
            raise ValueError("Invalid transaction or replay")
        call_id=h.get("call-id","")
        auth=h.get("authorization")
        tag=self.tag if method in ("ACK","BYE") else None
        if request(method,self.client_port,self.server_port,call_id,int(seq[1]),via[1],body,tag,auth)!=raw:
            raise ValueError("Noncanonical local request")
        if len(self.branches)>=8:
            raise ValueError("Transaction limit")
        self.branches.add(via[1])
        if self.stage=="new" and method=="REGISTER" and seq[1]=="1" and not auth and not body:
            self.registration=call_id
            self.stage="challenged"
            return response(raw,401,"Unauthorized",self.tag,challenge=self.nonce)
        if self.stage=="challenged" and method=="REGISTER" and seq[1]=="2" and call_id==self.registration and auth and not body:
            cn=re.search(r', cnonce="([0-9a-f]{32})"$',auth)
            uri=f"sip:{HOST}:{self.server_port}"
            if not cn or not hmac.compare_digest(auth,authorization(self.password,self.nonce,uri,cn[1])):
                raise ValueError("Fictional authentication rejected")
            self.stage="registered"
            return response(raw,200,"OK",self.tag)
        if self.stage=="registered" and method=="INVITE" and seq[1]=="1" and call_id!=self.registration and not auth and body:
            self.answer=answer(body,self.media_port,(0,8),2)
            self.offer=body
            self.dialog=call_id
            self.stage="awaiting-ack"
            return response(raw,200,"OK",self.tag,self.answer)
        if self.stage=="awaiting-ack" and method=="ACK" and seq[1]=="1" and call_id==self.dialog and not auth and not body:
            self.stage="active"
            return None
        if self.stage=="active" and method=="BYE" and seq[1]=="2" and call_id==self.dialog and not auth and not body:
            self.stage="closed"
            return response(raw,200,"OK",self.tag)
        raise ValueError("Unexpected local dialog transition")

def signaling_test():
    with local_socket() as client,local_socket() as server,local_socket() as left,local_socket() as right:
        cp,sp=client.getsockname()[1],server.getsockname()[1]
        password=secrets.token_hex(32)
        dialog=LocalDialog(cp,sp,right.getsockname()[1],password)
        reg=secrets.token_hex(16)
        call=secrets.token_hex(16)
        def req(method,cid,n,**kw):
            return request(method,cp,sp,cid,n,secrets.token_hex(16),**kw)
        def exchange(raw,expected):
            client.sendto(raw,server.getsockname())
            data,peer=server.recvfrom(MAX_WIRE+1)
            if peer!=client.getsockname() or data!=raw:
                raise RuntimeError("Unexpected local SIP peer")
            result=dialog.handle(data)
            if expected is None:
                if result is not None:
                    raise RuntimeError("Unexpected ACK response")
                return ""
            server.sendto(result,client.getsockname())
            data,peer=client.recvfrom(MAX_WIRE+1)
            start,h,body=parse(data)
            _,sent,_=parse(raw)
            if peer!=server.getsockname() or start!=expected or any(h[k]!=sent[k] for k in ("via","from","call-id","cseq")):
                raise RuntimeError("Local response correlation failed")
            return body
        exchange(req("REGISTER",reg,1),"SIP/2.0 401 Unauthorized")
        uri=f"sip:{HOST}:{sp}"
        auth=authorization(password,dialog.nonce,uri,secrets.token_hex(16))
        exchange(req("REGISTER",reg,2,auth=auth),"SIP/2.0 200 OK")
        offer=describe(left.getsockname()[1],(0,8),1)
        selected=agreed(offer,exchange(req("INVITE",call,1,body=offer),"SIP/2.0 200 OK"))
        exchange(req("ACK",call,1,tag=dialog.tag),None)
        if dialog.stage!="active":
            raise RuntimeError("Local dialog not active")
        payload=encode_pcm(struct.pack("<160h",*([1000,-1000]*80)),selected)
        for sender,receiver in ((left,right),(right,left)):
            packet=Packet(selected,1,160,123,payload).wire()
            player=Playout(selected,123,1,160)
            sender.sendto(packet,receiver.getsockname())
            if receive(receiver,sender.getsockname(),player,time.monotonic()+0.5)!=("queued",0) or player.pull()!=decode_pcm(payload,selected):
                raise RuntimeError("Local dialog RTP failed")
        exchange(req("BYE",call,2,tag=dialog.tag),"SIP/2.0 200 OK")
        if dialog.stage!="closed":
            raise RuntimeError("Local dialog not terminated")
        return {"registered":True,"authentication":"SHA-256","invite":True,"ack":True,"rtp_frames":2,"bye":True,"external_requests":0}
