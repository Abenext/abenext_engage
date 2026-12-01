# Offline Voice Studio — v0.1.15

Owner direction: develop the modules before selecting providers. Live E1 remains mandatory before enabling real calls or commercial usage. Draft-only implementation; no credentials, contact data, AI inference or telephony.

Existing abenext.com development site, after explicit operator approval:
    cd ~/frappe-bench
    bench --site abenext.com backup
    bench --site abenext.com reload-doc abx_engage doctype abx_engage_agent
    bench --site abenext.com clear-cache
    bench --site abenext.com clear-website-cache

No full migration. Verify Administrator can open /engage, save synthetic draft, reload and edit; non-admin/guest API calls denied; provider preferences optional and round-trip correctly; no real calls. If application worker imports are stale, schedule a controlled bench restart (shared bench impact); do not restart automatically. Fresh installations sync the DocType during install-app.

Provider selection is independent of country. The catalog contains named candidates and custom SIP/PBX/Other. Each selection shows an authored preparation manual and official provider resource where available. None are represented as live or verified adapters. Do not collect credentials in draft fields. Commercial access and endpoint details must be obtained from the provider. Existing names are preserved. Targeted reload updates the select field.

Version 0.1.15: main-navigation Voice Providers link and server-rendered directory before the E1 acceptance gate. Region and name filters are browsing aids; global/manual entries remain available. Voxtelesys and Microsoft Teams Phone are selectable draft candidates. Skype is displayed as retired, not selectable. Manuals remain readable without JavaScript. Choose-provider actions require loaded agent drafts. No secrets or live setup. If old page persists, check git HEAD, footer version and targeted schema reload. Cache clearing does not guarantee Python worker reload; use a scheduled shared-bench restart if necessary.

Version 0.1.15: screenshot showed only the static retired Skype card (1/1), consistent with missing or stale catalogue context. Public catalogue rendering now uses a generated snapshot of the canonical provider directory in the same template; it does not depend on the running Python worker to supply that public data. CI checks snapshot parity. Run `python release/sync_provider_catalog.py` after editing the canonical directory. Search supports name suggestions. The draft APIs and CSRF still require current workers and valid authorization; no security gate is relaxed. If necessary, schedule a shared-bench restart. No new schema in 0.1.15; sites older than 0.1.11 still need the targeted agent DocType reload.

Version 0.1.15: compact country-first selector replaces the public provider card grid. Choose a region, select a filtered provider, then native dialog shows the manual and draft configuration action. Global/manual entries remain available; retired Skype is informational only. Selected PK/GB/US region is carried into the agent draft on explicit choose action. No new schema or live connection changes.

Version 0.1.15: independent server-rendered routes `/engage`, `/engage_providers`, `/engage_agents`, `/engage_studio` share an administrator-only navy sidebar template. Provider directory selection navigates to a new agent draft with validated preference labels; separate Voice Studio only reviews saved greetings. The dashboard shows truthful readiness, no fake call counts. Remaining navigation is explicitly planned. No schema or live-call permission changes. Verify all four routes, mobile navigation, draft save and provider transfer; full Frappe route rendering and worker reload remain deployment checks.

Version 0.1.15: dedicated ABX Engage Voice Provider DocType and administrator-only GET/POST draft APIs. Voice Providers page lists latest 100 records, supports local search, Add Provider and Edit, country-first directory, manual popup and draft SIP/API metadata. No credentials or network requests to supplied endpoints, no real calls. Existing agent records still use preference labels, not a linked provider record. Upgrade with backup then `bench --site abenext.com reload-doc abx_engage doctype abx_engage_voice_provider`, then cache clears. Test synthetic data only. If old workers fail imports, schedule controlled restart. Live/permission/DB checks pending.

Version 0.1.16: optional link from AI Agent to saved Voice Provider draft; labels resolved server-side from the selected record, old unlinked drafts retained. No runtime connection. New Call History route shows isolated sanitized E1 proof only, never customer recordings or transcript. Backup and reload provider and agent DocTypes; reload call log if initial schema is absent. Verify all five pages and permissions. Live acceptance remains pending.
