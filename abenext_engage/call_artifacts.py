"""Private isolated proof artifacts. Not customer recordings or a playback API."""
import base64
import datetime as dt
import json
import os
import stat
import struct
import wave
from pathlib import Path
from abenext_engage.agent_policy import valid_id

MAX_TRACK=120*8000
ROLES=("tester","agent_sent")


def recording_policy(config):
    enabled=config.get("recording_enabled",False)
    consent=config.get("recording_consent_confirmed",False)
    days=config.get("artifact_retention_days",1)
    if type(enabled) is not bool or type(consent) is not bool or type(days) is not int or not 1<=days<=7:
        raise ValueError("Invalid private artifact policy")
    if enabled and not consent:
        raise ValueError("Explicit separate recording consent required")
    return enabled,days


def deadline(days,now=None):
    now=now or dt.datetime.now(dt.timezone.utc)
    return (now+dt.timedelta(days=days)).isoformat()


def ulaw_sample(value):
    value=(~value)&255
    magnitude=(((value&15)<<3)+132)<<((value>>4)&7)
    return 132-magnitude if value&128 else magnitude-132


ULAW_TABLE=tuple(struct.pack("<h",ulaw_sample(i)) for i in range(256))


class Tracks:
    """Separate concatenated received/sent audio, not synchronized call recording."""
    def __init__(self,enabled):
        self.enabled=enabled
        self.buffers={role:bytearray() for role in ROLES}
        self.truncated=False

    def append(self,role,payload):
        if not self.enabled:
            return
        if role not in self.buffers or not isinstance(payload,str) or len(payload)>16384:
            raise ValueError("Invalid recording media")
        data=base64.b64decode(payload,validate=True)
        target=self.buffers[role]
        remaining=MAX_TRACK-len(target)
        if len(data)>remaining:
            self.truncated=True
        target.extend(data[:remaining])

    def write(self,result):
        written=[]
        if not self.enabled:
            return written
        for role,data in self.buffers.items():
            if not data:
                continue
            path=result.with_name(result.stem+"-"+role+".wav")
            fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
            with os.fdopen(fd,"wb") as stream:
                with wave.open(stream,"wb") as audio:
                    audio.setnchannels(1)
                    audio.setsampwidth(2)
                    audio.setframerate(8000)
                    audio.writeframes(b"".join(ULAW_TABLE[x] for x in data))
                stream.flush()
                os.fsync(stream.fileno())
            written.append(role)
        return written


def read_private_json(path):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as stream:
        info=os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid()
                or info.st_mode&0o077 or info.st_size>2_000_000):
            raise ValueError("Unsafe evidence file")
        value=json.loads(stream.read(2_000_001))
        if not isinstance(value,dict):
            raise ValueError("Invalid evidence")
        return value


def exact_paths(private,name):
    if not valid_id(name):
        raise ValueError("Invalid attempt ID")
    stem="engage-e1-"+name
    return {"evidence":Path(private)/(stem+".json"),
            **{role:Path(private)/(stem+"-"+role+".wav") for role in ROLES}}


def protected_exists(path):
    try:
        st=path.lstat()
    except FileNotFoundError:
        return False
    if not stat.S_ISREG(st.st_mode) or st.st_uid!=os.getuid() or st.st_mode&0o077:
        raise ValueError("Unsafe private artifact")
    return True


def metadata(data):
    """No content, numbers, filenames, credentials or unrestricted provider fields."""
    tracks=data.get("recording_tracks")
    transcript=data.get("transcript")
    retention=data.get("artifact_delete_by_utc")
    try:
        value=dt.datetime.fromisoformat(retention)
        retention=value.isoformat() if value.tzinfo is not None else None
    except (ValueError,TypeError):
        retention=None
    return {"recording_requested":data.get("recording_requested") is True,
            "recording_tracks":[role for role in ROLES if isinstance(tracks,list) and role in tracks],
            "recording_truncated":data.get("recording_truncated") is True,
            "transcript_entries":min(100,len(transcript)) if isinstance(transcript,list) else None,
            "artifact_delete_by_utc":retention}
