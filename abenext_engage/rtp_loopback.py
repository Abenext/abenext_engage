"""Strict local SDP/RTP negotiation and bidirectional UDP transport acceptance.

A closed synthetic harness only, not a general SDP parser or SIP endpoint.
Never opens a socket on a public interface or sends to a non-loopback address.
"""
import re
import secrets
import socket
import struct
import time
from dataclasses import dataclass
from abenext_engage.rtp_media import CODECS,Packet,Playout,encode_pcm,decode_pcm,SAMPLES

HOST="127.0.0.1"
TIMEOUT=0.5

@dataclass(frozen=True)
class Description:
    port:int
    payloads:tuple
    session_id:int

def describe(port,payloads,session_id):
    if type(port) is not int or not 1024<=port<=65535 or type(session_id) is not int or not 0<session_id<2**63:
        raise ValueError("Invalid local session")
    if not isinstance(payloads,tuple) or not payloads or len(payloads)>2 or any(type(pt) is not int or pt not in CODECS for pt in payloads) or len(set(payloads))!=len(payloads):
        raise ValueError("Unsupported local payload list")
    lines=["v=0",f"o=- {session_id} 1 IN IP4 {HOST}","s=Abenext local RTP test",f"c=IN IP4 {HOST}","t=0 0",
           "m=audio "+str(port)+" RTP/AVP "+" ".join(map(str,payloads)),
           *[f"a=rtpmap:{pt} {CODECS[pt]}/8000" for pt in payloads],"a=ptime:20","a=sendrecv"]
    return "\r\n".join(lines)+"\r\n"

def parse_description(raw):
    if not isinstance(raw,str) or not 0<len(raw)<=1024 or not raw.isascii() or not raw.endswith("\r\n"):
        raise ValueError("Invalid local SDP")
    lines=raw[:-2].split("\r\n")
    if len(lines) not in (9,10):
        raise ValueError("Unsupported SDP structure")
    origin=re.fullmatch(r"o=- ([1-9][0-9]{0,18}) 1 IN IP4 127\.0\.0\.1",lines[1])
    media=re.fullmatch(r"m=audio ([1-9][0-9]{0,4}) RTP/AVP (0|8)(?: (0|8))?",lines[5])
    if not origin or not media:
        raise ValueError("Unsupported SDP session or media")
    port=int(media[1])
    payloads=tuple(int(pt) for pt in media.groups()[1:] if pt is not None)
    session_id=int(origin[1])
    # Canonical strict subset: rejects duplicate attributes, external IPs, unsupported
    # clocks, directions, dynamic payloads, extra streams, crypto and ICE.
    if describe(port,payloads,session_id)!=raw:
        raise ValueError("Unsupported local SDP profile")
    return Description(port,payloads,session_id)

def answer(offer,port,supported,session_id):
    remote=parse_description(offer)
    if not isinstance(supported,tuple) or not supported or any(type(pt) is not int or pt not in CODECS for pt in supported):
        raise ValueError("Invalid local codec list")
    common=tuple(pt for pt in remote.payloads if pt in supported)
    if not common:
        raise ValueError("No shared local codec")
    return describe(port,(common[0],),session_id)

def agreed(offer,response):
    a,b=parse_description(offer),parse_description(response)
    if len(b.payloads)!=1 or b.payloads[0] not in a.payloads or a.port==b.port:
        raise ValueError("Answer does not select offered codec or distinct endpoint")
    return b.payloads[0]

def local_socket():
    sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
    try:
        sock.bind((HOST,0))
        sock.settimeout(TIMEOUT)
        return sock
    except Exception:
        sock.close()
        raise

def receive(sock,expected,player,deadline):
    if not isinstance(expected,tuple) or len(expected)!=2 or expected[0]!=HOST or type(expected[1]) is not int or not 1024<=expected[1]<=65535:
        raise ValueError("Loopback peer required")
    rejected=0
    for _ in range(8):
        remaining=deadline-time.monotonic()
        if remaining<=0:
            raise TimeoutError("Local RTP deadline")
        sock.settimeout(min(TIMEOUT,remaining))
        raw,peer=sock.recvfrom(2048)
        if peer!=expected:
            rejected+=1
            continue
        try:
            state=player.push(raw)
        except ValueError:
            rejected+=1
            continue
        return state,rejected
    raise RuntimeError("Local RTP reject limit")

def transport_test():
    results=[]
    for selected in (0,8):
        with local_socket() as left,local_socket() as right,local_socket() as stranger:
            lp,rp=left.getsockname()[1],right.getsockname()[1]
            offer=describe(lp,(0,8),secrets.randbelow(2**62)+1)
            response=answer(offer,rp,(selected,),secrets.randbelow(2**62)+1)
            pt=agreed(offer,response)
            if pt!=selected:
                raise RuntimeError("Wrong negotiated codec")
            source=struct.pack("<160h",*([1000,-1000]*80))
            payload=encode_pcm(source,pt)
            expected_pcm=decode_pcm(payload,pt)
            counts=[]
            # No packet loss is intentionally induced in this transport test.
            # Reorder and loss are tested separately by rtp_media.self_test.
            for sender,receiver in ((left,right),(right,left)):
                origin=sender.getsockname()
                destination=receiver.getsockname()
                ssrc=secrets.randbits(32)
                seq=secrets.randbits(16)
                stamp=secrets.randbits(32)
                packet=Packet(pt,seq,stamp,ssrc,payload).wire()
                player=Playout(pt,ssrc,seq,stamp)
                stranger.sendto(packet,destination)
                # Receive the wrong peer separately so ordering across two UDP
                # sockets is not assumed by the subsequent valid-packet assertion.
                raw,peer=receiver.recvfrom(2048)
                if peer==origin or raw!=packet or peer!=stranger.getsockname():
                    raise RuntimeError("Unexpected isolated peer probe")
                sender.sendto(b"invalid",destination)
                sender.sendto(packet,destination)
                state,rejected=receive(receiver,origin,player,time.monotonic()+TIMEOUT)
                if state!="queued" or rejected!=1 or player.pull()!=expected_pcm:
                    raise RuntimeError("Local RTP receive failed")
                counts.append(rejected+1)
            results.append({"codec":CODECS[pt],"negotiated":True,"bidirectional":True,"frames":2,"rejected":sum(counts),"external_requests":0})
    return results
