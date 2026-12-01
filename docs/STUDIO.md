# Offline Voice Studio — v0.1.9

Owner direction: develop the modules before selecting providers. Live E1 remains mandatory before enabling real calls or commercial usage. Draft-only implementation; no credentials, contact data, AI inference or telephony.

Existing abenext.com development site, after explicit operator approval:
    cd ~/frappe-bench
    bench --site abenext.com backup
    bench --site abenext.com reload-doc abx_engage doctype abx_engage_agent
    bench --site abenext.com clear-cache
    bench --site abenext.com clear-website-cache

No full migration. Verify Administrator can open /engage, save synthetic draft, reload and edit; non-admin/guest API calls denied; provider preferences optional and round-trip correctly; no real calls. If application worker imports are stale, schedule a controlled bench restart (shared bench impact); do not restart automatically. Fresh installations sync the DocType during install-app.

Country preferences: Pakistan, United Kingdom (London), United States (USA), or Other with a custom country label. Zong, Twilio, custom SIP/PBX, and custom provider names are optional candidate labels only, not validated availability. Country-specific option filtering is UI and server enforced. Existing drafts remain unselected; no real provider integration, billing, routing, or credentials. The original isolated Twilio E1 proof is unchanged.
