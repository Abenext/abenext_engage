"""Fixed namespace choices, never supplied by an HTTP request."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Paths:
    incoming: str
    consent: str
    artifacts: str
    status: str
    media: str
    health: str

def make(prefix):
    if prefix not in ("/engage-live","/engage-test"):
        raise ValueError("Fixed telephone namespace required")
    return Paths(*(prefix+"/"+p for p in ("incoming","consent","artifact-consent","status","media","health")))

LIVE=make("/engage-live")
TEST=make("/engage-test")
