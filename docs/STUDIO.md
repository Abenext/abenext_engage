# Offline Voice Studio — v0.1.11

Owner direction: develop the modules before selecting providers. Live E1 remains mandatory before enabling real calls or commercial usage. Draft-only implementation; no credentials, contact data, AI inference or telephony.

Existing abenext.com development site, after explicit operator approval:
    cd ~/frappe-bench
    bench --site abenext.com backup
    bench --site abenext.com reload-doc abx_engage doctype abx_engage_agent
    bench --site abenext.com clear-cache
    bench --site abenext.com clear-website-cache

No full migration. Verify Administrator can open /engage, save synthetic draft, reload and edit; non-admin/guest API calls denied; provider preferences optional and round-trip correctly; no real calls. If application worker imports are stale, schedule a controlled bench restart (shared bench impact); do not restart automatically. Fresh installations sync the DocType during install-app.

Provider selection is independent of country. The catalog contains named candidates and custom SIP/PBX/Other. Each selection shows an authored preparation manual and official provider resource where available. None are represented as live or verified adapters. Do not collect credentials in draft fields. Commercial access and endpoint details must be obtained from the provider. Existing names are preserved. Targeted reload updates the select field.

Version 0.1.11: main-navigation Voice Providers link and server-rendered directory before the E1 acceptance gate. Region and name filters are browsing aids; global/manual entries remain available. Voxtelesys and Microsoft Teams Phone are selectable draft candidates. Skype is displayed as retired, not selectable. Manuals remain readable without JavaScript. Choose-provider actions require loaded agent drafts. No secrets or live setup. If old page persists, check git HEAD, footer version and targeted schema reload. Cache clearing does not guarantee Python worker reload; use a scheduled shared-bench restart if necessary.
