# Consolidated 12-point owner request — v0.1.77

No production gates are opened. The repository and installed development version remain distinct.

| Point | Evidence and remaining work |
|---|---|
| 1 SIP/PBX | Existing route contract and provider credentials; media bridge and carrier interoperability pending |
| 2 incoming calls | Existing isolated Twilio proof; actual test and production routing pending |
| 3 outgoing calls | Existing isolated proof; actual acceptance pending |
| 4 continuous voice | Existing bounded browser turns, not full-duplex; streaming acceptance pending |
| 5 messaging webhooks | New synthetic signed callback rehearsal through saved route; public callback endpoints and durable live ingress pending |
| 6 automatic AI replies | Existing parallel fictional AI preview; live inbox/outbox and automatic dispatch pending |
| 7 website chat | New local callback rehearsal; public guest widget and abuse controls pending |
| 8 Messenger / Instagram | Messenger one-shot fixed test transport added with existing account/recipient allowlist; Instagram Facebook Login requires verified linked Page ID and scoped recipient, not inferred from Instagram ID |
| 9 scheduled calls | Existing simulation; actual dialing gate pending |
| 10 AI review | Existing explicit isolated draft generation; automatic review pending |
| 11 onboarding | Existing administrator preview; commercial self-service and tenant acceptance pending |
| 12 install/upgrade | Existing fresh isolated ZIP install; new CLI read-only upgrade plan; automated production rollback/upgrade pending |

Upgrade planning: fetch upstream/main separately, then run bench --site SITE execute abenext_engage.upgrade_plan.plan. It reads Git history and schema, does not change source, secrets or database. Requires existing Git clone; review other sites using the same bench before maintenance. Never run bench migrate on customer sites. No provider request or live message was executed in development.

Messenger Send API reference: https://developers.facebook.com/docs/messenger-platform/send-messages/ ; existing Graph version retained. Test only on the dedicated allowlisted isolated site, consenting recipient must have initiated conversation within allowed messaging window, explicit confirmation, one attempt marker, no retry. Instagram transport not implemented in this increment because documented Facebook Login send endpoint requires the linked Page ID rather than saved IG account ID.

v0.1.78 update: point 8 now has both Messenger and Instagram isolated test send adapters. Instagram validates the exact approved linked Page using the saved Page access token immediately before the test POST. No real provider request made by development. This does not complete production delivery or any other open milestone.

v0.1.80: loopback HTTP test harness exercises actual signed callback request handling, local response and durable replay with fixed synthetic data; website widget is a local test page only. Voice Studio turn race guards improved. SIP/PBX media, live calls, full-duplex, public callbacks, automatic provider AI replies, scheduled calls/reviews, self-service and automatic customer upgrade are not complete.

v0.1.84: consolidated test release, 12-milestone readiness matrix on existing onboarding page, local HTTP/UDP/SIP smoke, isolated approved SIP TLS connectivity test, and upgraded preflight. All remaining production functionality is still tracked; no commercial activation.
