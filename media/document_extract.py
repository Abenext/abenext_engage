"""Resource-bounded private operator parser. Reads bytes from stdin, no uploads."""
import json
import resource
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from abenext_engage.document_policy import extract,MAX_FILE


def main():
    try:
        resource.setrlimit(resource.RLIMIT_AS,(512*1024*1024,512*1024*1024))
        resource.setrlimit(resource.RLIMIT_CPU,(8,8))
        content=extract(sys.stdin.buffer.read(MAX_FILE+1),sys.argv[1])
        print(json.dumps({"ok":True,"content":content},ensure_ascii=False))
    except Exception:
        print(json.dumps({"ok":False}))


if __name__=="__main__":
    main()
