"""Local Twilio/Gemini audio conversion. No sockets, credentials or call authority."""
import struct
from abenext_engage.rtp_media import decode_pcm, encode_pcm

FRAME=160
MAX_CHUNK=48000

class TelephoneAudio:
    """20 ms PCMU ingress to PCM16/16k; PCM16/24k egress to PCMU/8k.
    Chunk boundaries are independent of audio frames. Simple interpolation and
    three-sample averaging are prototype resampling, not production DSP.
    """
    def __init__(self):
        self._in=bytearray()
        self._out=bytearray()
        self._previous=None

    def ingress(self, data):
        if not isinstance(data,bytes) or len(data)>MAX_CHUNK:
            raise ValueError("Invalid telephone audio chunk")
        self._in.extend(data)
        frames=[]
        while len(self._in)>=FRAME:
            pcm=decode_pcm(bytes(self._in[:FRAME]),0)
            del self._in[:FRAME]
            values=[]
            for sample in struct.unpack("<160h",pcm):
                previous=sample if self._previous is None else self._previous
                values.extend(((previous+sample)//2,sample))
                self._previous=sample
            frames.append(struct.pack("<320h",*values))
        return frames

    def egress(self, data):
        if not isinstance(data,bytes) or len(data)>MAX_CHUNK:
            raise ValueError("Invalid AI audio chunk")
        self._out.extend(data)
        frames=[]
        while len(self._out)>=960:
            samples=struct.unpack("<480h",self._out[:960])
            del self._out[:960]
            pcm=struct.pack("<160h",*(sum(samples[i:i+3])//3 for i in range(0,480,3)))
            frames.append(encode_pcm(pcm,0))
        return frames

    def finish_output(self):
        """Pad a final partial frame with silence; reject incomplete PCM sample."""
        if len(self._out)%2:
            self._out.clear()
            raise ValueError("Incomplete PCM sample")
        if not self._out:
            return []
        return self.egress(bytes(960-len(self._out)))

    def interrupt_output(self):
        """Discard pending unplayed partial audio on interruption."""
        self._out.clear()

def self_test():
    source=encode_pcm(struct.pack("<160h",*([1000]*160)),0)
    adapter=TelephoneAudio()
    assert not adapter.ingress(source[:73])
    incoming=adapter.ingress(source[73:])
    if len(incoming)!=1 or len(incoming[0])!=640:
        raise RuntimeError("Ingress frame mismatch")
    pcm=struct.pack("<480h",*([1000]*480))
    assert not adapter.egress(pcm[:319])
    outgoing=adapter.egress(pcm[319:])
    if len(outgoing)!=1 or len(outgoing[0])!=160:
        raise RuntimeError("Egress frame mismatch")
    if any(abs(n-1000)>64 for n in struct.unpack("<160h",decode_pcm(outgoing[0],0))):
        raise RuntimeError("Codec approximation outside tolerance")
    return {"passed":True,"ingress_hz":16000,"egress_hz":8000,"provider_pcm_hz":24000,"frame_ms":20,"external_requests":0}
