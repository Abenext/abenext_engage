"""Bounded local RTP/G.711 building block, not a SIP or secure media endpoint.

Only RTP v2 fixed headers, static payload types 0/8, mono 8 kHz, exactly
160 samples per 20ms packet. No sockets, SDP negotiation, RTCP, SRTP or AI.
"""
import struct
from bisect import bisect_left
from dataclasses import dataclass
from functools import lru_cache

SAMPLES=160
CODECS={0:"PCMU",8:"PCMA"}
WINDOW=8

def decode_sample(value,pt):
    if type(value) is not int or not 0<=value<=255 or pt not in CODECS:
        raise ValueError("Invalid G.711 sample")
    if pt==0:
        n=value^255
        magnitude=(((n&15)<<3)+132)<<((n>>4)&7)
        return 132-magnitude if n&128 else magnitude-132
    n=value^85
    segment=(n>>4)&7
    magnitude=(n&15)<<4
    magnitude=(magnitude+8 if segment==0 else (magnitude+264)<<(segment-1))
    return magnitude if n&128 else -magnitude

@lru_cache(maxsize=2)
def levels(pt):
    if pt not in CODECS:
        raise ValueError("Unsupported codec")
    # Nearest decoded quantization level, not a claim of bit-exact encoder conformance.
    pairs=sorted((decode_sample(n,pt),n) for n in range(256))
    return tuple(x[0] for x in pairs),tuple(x[1] for x in pairs)

def decode_pcm(payload,pt):
    if not isinstance(payload,bytes) or len(payload)!=SAMPLES or pt not in CODECS:
        raise ValueError("One G.711 frame required")
    return struct.pack("<160h",*(decode_sample(n,pt) for n in payload))

def encode_pcm(pcm,pt):
    if not isinstance(pcm,bytes) or len(pcm)!=SAMPLES*2:
        raise ValueError("One little-endian PCM16 frame required")
    values,codes=levels(pt)
    output=bytearray()
    for sample in struct.unpack("<160h",pcm):
        index=bisect_left(values,sample)
        if index==len(values):
            index-=1
        elif index and sample-values[index-1]<=values[index]-sample:
            index-=1
        output.append(codes[index])
    return bytes(output)

@dataclass(frozen=True)
class Packet:
    pt:int
    sequence:int
    timestamp:int
    ssrc:int
    payload:bytes
    marker:bool=False

    def wire(self):
        for value,maximum in ((self.pt,127),(self.sequence,65535),(self.timestamp,4294967295),(self.ssrc,4294967295)):
            if type(value) is not int or not 0<=value<=maximum:
                raise ValueError("Invalid RTP header")
        if self.pt not in CODECS or type(self.marker) is not bool or not isinstance(self.payload,bytes) or len(self.payload)!=SAMPLES:
            raise ValueError("Unsupported RTP profile")
        return struct.pack("!BBHII",128,self.pt|(128 if self.marker else 0),self.sequence,self.timestamp,self.ssrc)+self.payload

def parse(raw):
    if not isinstance(raw,bytes) or len(raw)!=12+SAMPLES:
        raise ValueError("Invalid RTP packet size")
    flags,typ,seq,stamp,ssrc=struct.unpack("!BBHII",raw[:12])
    if flags!=128 or typ&127 not in CODECS:
        raise ValueError("Unsupported RTP header/codec")
    return Packet(typ&127,seq,stamp,ssrc,raw[12:],bool(typ&128))

class Playout:
    """Explicit caller-paced 20ms frames; no timer or adaptive jitter algorithm."""
    def __init__(self,pt,ssrc,sequence,timestamp):
        Packet(pt,sequence,timestamp,ssrc,bytes(SAMPLES)).wire()
        self.pt,self.ssrc,self.sequence,self.timestamp=pt,ssrc,sequence,timestamp
        self.pending={}
        self.received=0
        self.duplicates=0
        self.late=0
        self.lost=0

    def push(self,raw):
        p=parse(raw)
        if p.pt!=self.pt or p.ssrc!=self.ssrc:
            raise ValueError("RTP stream identity mismatch")
        delta=(p.sequence-self.sequence)&65535
        if delta>=32768:
            self.late+=1
            return "late"
        if delta>=WINDOW:
            raise ValueError("RTP packet outside bounded reorder window")
        if p.timestamp!=(self.timestamp+delta*SAMPLES)&4294967295:
            raise ValueError("RTP timestamp mismatch")
        if p.sequence in self.pending:
            if p!=self.pending[p.sequence]:
                raise ValueError("Conflicting RTP replay")
            self.duplicates+=1
            return "duplicate"
        self.pending[p.sequence]=p
        self.received+=1
        return "queued"

    def pull(self):
        p=self.pending.pop(self.sequence,None)
        self.sequence=(self.sequence+1)&65535
        self.timestamp=(self.timestamp+SAMPLES)&4294967295
        if p is None:
            self.lost+=1
            return bytes(SAMPLES*2)
        return decode_pcm(p.payload,p.pt)

def self_test():
    results=[]
    for pt,codec in CODECS.items():
        source=struct.pack("<160h",*([1000,-1000]*80))
        encoded=encode_pcm(source,pt)
        decoded=decode_pcm(encoded,pt)
        if any(abs(a-b)>64 for a,b in zip(struct.unpack("<160h",source),struct.unpack("<160h",decoded))):
            raise RuntimeError("Codec approximation outside local test tolerance")
        start=65535
        timestamp=4294967200
        def packet(delta):
            return Packet(pt,(start+delta)&65535,(timestamp+delta*SAMPLES)&4294967295,123,encoded).wire()
        player=Playout(pt,123,start,timestamp)
        if player.push(packet(1))!="queued" or player.push(packet(0))!="queued" or player.push(packet(1))!="duplicate":
            raise RuntimeError("Unexpected reorder state")
        if player.pull()!=decoded or player.pull()!=decoded or player.pull()!=bytes(SAMPLES*2) or player.push(packet(0))!="late":
            raise RuntimeError("Unexpected playout state")
        if (player.received,player.duplicates,player.lost,player.late)!=(2,1,1,1):
            raise RuntimeError("Unexpected media counters")
        results.append({"codec":codec,"clock_hz":8000,"frame_ms":20,"received":2,"duplicate":1,"missing":1,"late":1})
    return results
