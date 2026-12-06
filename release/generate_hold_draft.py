#!/usr/bin/env python3
"""Generate an original instrumental hold draft; not an approved asset."""
import argparse
import hashlib
import math
import os
import struct
import wave
from pathlib import Path

def generate(path):
    rate=8000
    notes=(261.626,329.628,391.995,523.251,293.665,349.228,440.0,392.0)
    pcm=bytearray()
    for i in range(rate*8):
        t=i/rate
        k=min(7,int(t))
        phase=t-k
        envelope=min(1,phase/.08,(1-phase)/.25)*min(1,t/.2,(8-t)/.3)
        f=notes[k]
        value=.17*envelope*(math.sin(2*math.pi*f*t)+.25*math.sin(2*math.pi*2*f*t))
        pcm.extend(struct.pack("<h",int(value*32767)))
    path=Path(path)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"wb") as stream:
        with wave.open(stream,"wb") as w:
            w.setnchannels(1);w.setsampwidth(2);w.setframerate(rate);w.writeframes(pcm)
    return hashlib.sha256(path.read_bytes()).hexdigest()

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output")
    args=parser.parse_args()
    print("Draft SHA256:",generate(args.output))
    print("REVIEW REQUIRED — not automatically approved or provisioned.")
