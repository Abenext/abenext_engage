"""Explicit local key setup and retention cleanup; no provider access."""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from abenext_engage.live_artifact_crypto import initialize
from abenext_engage.live_call_ledger import Ledger

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--private",required=True,type=Path)
    p.add_argument("--initialize",action="store_true")
    p.add_argument("--purge-expired",action="store_true")
    a=p.parse_args()
    if a.private.name!="private" or a.private.is_symlink() or not a.private.is_dir() or a.initialize==a.purge_expired:
        raise ValueError("Choose one authorized maintenance action")
    if a.initialize:
        print(json.dumps({"artifact_key":initialize(a.private),"live_enabled":False}))
    else:
        ledger=Ledger(a.private)
        print(json.dumps({"expired_removed":ledger.purge_expired() if ledger.path.exists() else 0,"live_enabled":False}))
if __name__=="__main__":main()
