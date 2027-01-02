"""Pure nginx configuration patching for an explicitly selected HTTPS vhost.

No filesystem writes, privilege escalation or service reloads. Reject ambiguous
or unsupported layouts rather than guessing which customer's vhost to modify.
"""
import re

TOKEN = re.compile(r"""\s+|\#[^\n]*|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|[{};]|(?:\\.|[^\s{};#"'\\])+""")
PATHS = ("health", "incoming", "consent", "artifact-consent", "status", "media")


def tokens(source):
    result = []
    pos = 0
    while pos < len(source):
        match = TOKEN.match(source, pos)
        if not match:
            raise ValueError("Unsupported nginx syntax")
        value = match.group()
        if not value.isspace() and not value.startswith("#"):
            result.append((value, pos, match.end()))
        pos = match.end()
    return result


def patch(source, site, port):
    if not re.fullmatch(r"[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?", site) or "." not in site:
        raise ValueError("Exact lowercase hostname required")
    if site == "abenext.com" or type(port) is not int or not 1024 <= port <= 65535:
        raise ValueError("Excluded site or invalid port")
    stack, directive, servers = [], [], []
    for token, start, end in tokens(source):
        if token == "{":
            block = {"header": directive, "start": start, "directives": [], "children": []}
            if stack:
                stack[-1]["children"].append(block)
            stack.append(block)
            directive = []
        elif token == ";":
            if stack:
                stack[-1]["directives"].append(directive)
            directive = []
        elif token == "}":
            if directive or not stack:
                raise ValueError("Unbalanced nginx configuration")
            block = stack.pop()
            if block["header"] == ["server"]:
                servers.append(block)
        else:
            directive.append(token)
    if stack or directive:
        raise ValueError("Unbalanced nginx configuration")
    candidates = []
    for block in servers:
        ds = block["directives"]
        names = [d[1:] for d in ds if d and d[0] == "server_name"]
        ssl = any(d and d[0] == "listen" and "ssl" in d[1:] for d in ds)
        if ssl and any(site in n for n in names):
            if names != [[site]]:
                raise ValueError("Shared or ambiguous HTTPS vhost")
            candidates.append(block)
    if len(candidates) != 1:
        raise ValueError("Exactly one dedicated HTTPS vhost required")
    block = candidates[0]
    # Includes can hide conflicting routes. Do not automatically edit those layouts.
    # Certbot's own TLS options file is known and holds no locations.
    if any(d and d[0] == "include" and d[1:] != ["/etc/letsencrypt/options-ssl-nginx.conf"] for d in block["directives"]):
        raise ValueError("Review included vhost configuration manually")
    begin = "# BEGIN ABENEXT ENGAGE MANAGED " + site
    end = "# END ABENEXT ENGAGE MANAGED " + site
    lines = ["", "    " + begin]
    for path in PATHS:
        lines.extend(["    location = /engage-live/" + path + " {",
                      "        proxy_pass http://127.0.0.1:" + str(port) + ";",
                      "        proxy_http_version 1.1;",
                      "        proxy_set_header Host $host;",
                      "        proxy_set_header X-Twilio-Signature $http_x_twilio_signature;",
                      "        access_log off;",
                      "        client_max_body_size 16k;"])
        if path == "media":
            lines.extend(["        proxy_set_header Upgrade $http_upgrade;",
                          '        proxy_set_header Connection "upgrade";',
                          "        proxy_read_timeout 120s;",
                          "        proxy_send_timeout 120s;"])
        lines.append("    }")
    lines.extend(["    " + end, ""])
    addition = "\n".join(lines)
    pos = block["start"] + 1
    if source.startswith(addition, pos):
        return source
    if begin in source or end in source:
        raise ValueError("Existing managed block differs; review before update")
    if any(child["header"] and child["header"][0] == "location" and
           any("engage-live" in v for v in child["header"][1:])
           for child in block["children"]):
        raise ValueError("Existing media route requires manual review")
    return source[:pos] + addition + source[pos:]
