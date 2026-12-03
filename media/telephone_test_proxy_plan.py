"""Print exact nginx locations; never edit nginx or reload."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from abenext_engage.telephone_paths import TEST
def plan():
    lines=[]
    for path in (TEST.health,TEST.incoming,TEST.consent,TEST.artifacts,TEST.status,TEST.media):
        lines.extend(["location = "+path+" {","    proxy_pass http://127.0.0.1:18766;","    proxy_http_version 1.1;","    proxy_set_header Host $host;","    proxy_set_header X-Forwarded-Proto https;","    access_log off;","    client_max_body_size 16k;","    proxy_read_timeout 120s;"])
        if path==TEST.media:lines.extend(["    proxy_set_header Upgrade $http_upgrade;","    proxy_set_header Connection \"upgrade\";"])
        lines.append("}")
    return "\n".join(lines)
if __name__=="__main__":print(plan())
