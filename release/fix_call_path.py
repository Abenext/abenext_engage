#!/usr/bin/env python3
"""Let Twilio reach the voice service: add the six /engage-live/ addresses to this site's
HTTPS block in nginx. Nothing else is changed; no other site's block is touched.

  python3 apps/abenext_engage/release/fix_call_path.py --site erp.example.com            look only
  python3 apps/abenext_engage/release/fix_call_path.py --site erp.example.com --apply    change it

It keeps a backup, tests the configuration before the reload and puts the old file back
if anything fails. Run it from the bench folder. Run it again after "bench setup nginx",
which writes a new file without these addresses.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nginx_site_patch import patch, tokens  # noqa: E402


class Stop(Exception):
    pass


def run(*args, data=None):
    prefix = [] if os.geteuid() == 0 else ["sudo"]
    done = subprocess.run([*prefix, *map(str, args)], input=data, text=True, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, timeout=60)
    if done.returncode:
        raise Stop(args[0] + " failed: " + done.stderr.strip()[-600:])
    return done.stdout


def service(site, port):
    """The voice service of exactly this site must answer here before nginx points to it."""
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open("http://127.0.0.1:" + str(port) + "/engage-live/health", timeout=5) as answer:
            data = json.loads(answer.read(2048))
    except (OSError, ValueError):
        raise Stop("The voice service does not answer on port " + str(port) + ". Restart it first.") from None
    if data.get("service") != "abenext-engage-media" or data.get("site") != site:
        raise Stop("Port " + str(port) + " belongs to another service.")


def answers(site):
    """What a caller gets on the public address, asked on this machine."""
    base = ["curl", "--silent", "--insecure", "--max-time", "10", "--noproxy", "*", "--http1.1", "--resolve",
            site + ":443:127.0.0.1", "--write-out", "\n%{http_code}"]
    url = "https://" + site + "/engage-live/"

    def ask(*extra):
        out = subprocess.run([*base, *extra], text=True, stdout=subprocess.PIPE, timeout=20).stdout
        body, _, code = out.rpartition("\n")
        return code, body
    health = ask(url + "health")
    consent = ask("--data", "CallSid=check", url + "consent")
    media = ask("--header", "Connection: Upgrade", "--header", "Upgrade: websocket", "--header",
                "Sec-WebSocket-Version: 13", "--header", "Sec-WebSocket-Key: ZW5nYWdlLXBhdGhjaGVjaw==", url + "media")
    return {"health": health[0] == "200" and "abenext-engage-media" in health[1],
            "after pressing 1": consent == ("403", "Unavailable"), "voice": media[0] == "403"}


def find(site, port):
    """The one loaded file that holds this site's HTTPS block."""
    names = re.findall(r"^# configuration file (.+):$", run("nginx", "-T"), re.M)
    seen, reasons = {}, []
    for name in names:
        real = run("readlink", "-f", "--", name).strip()
        if real in seen:
            continue
        source = run("cat", "--", real)
        seen[real] = source
        if site not in source:
            continue
        try:
            changed = patch(source, site, port)
        except ValueError as exc:
            if any(token == "server_name" for token, _, _ in tokens(source)):
                reasons.append(real + ": " + str(exc))
            continue
        return Path(real), source, changed
    raise Stop("No HTTPS block of this site could be changed safely.\n  " + "\n  ".join(reasons or ["not found in nginx"]))


def write(path, content):
    temp = run("mktemp", str(path.parent / ".engage-nginx-XXXXXXXX")).strip()
    try:
        run("cp", "--preserve=all", "--", path, temp)
        run("tee", temp, data=content)
        run("mv", "-T", "--", temp, path)
    finally:
        run("rm", "-f", "--", temp)


def reload():
    run("nginx", "-t")
    run("nginx", "-s", "reload")
    time.sleep(2)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--site", required=True)
    parser.add_argument("--bench", default=".")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    config = Path(args.bench) / "sites" / args.site / "site_config.json"
    if not config.is_file():
        raise Stop("Run this from the bench folder; " + str(config) + " was not found.")
    port = json.loads(config.read_text()).get("abenext_engage_live_media_port")
    if isinstance(port, str) and port.isdecimal():
        port = int(port)
    if type(port) is not int:
        raise Stop("This site has no voice service port yet.")
    service(args.site, port)
    print("Voice service answers on port", port)
    path, old, new = find(args.site, port)
    print("nginx file:", path)
    if old == new:
        print("The addresses are already there.")
    elif not args.apply:
        print("The six /engage-live/ addresses are missing. Run again with --apply to add them.")
        return
    else:
        run("nginx", "-t")
        backup = run("mktemp", "/var/backups/engage-nginx-XXXXXXXX").strip()
        run("cp", "--preserve=all", "--", path, backup)
        print("Backup:", backup)
        write(path, new)
        try:
            reload()
            if not answers(args.site)["health"]:
                raise Stop("The voice service still does not answer on the public address.")
        except BaseException:
            write(path, old)
            reload()
            print("Something failed; the old nginx file is back.")
            raise
    result = answers(args.site)
    for name, good in result.items():
        print(("OK    " if good else "FAILS ") + name)
    print("DONE: calls can reach the voice service." if all(result.values()) else "NOT READY: send this output to Abenext.")


if __name__ == "__main__":
    try:
        main()
    except Stop as exc:
        sys.exit("STOPPED, nothing left changed: " + str(exc))
