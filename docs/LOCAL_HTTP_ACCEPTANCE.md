# Local callback and widget acceptance v0.1.80

Run from the repository using python -m abenext_engage.local_chat_http --confirm-local-test. It binds 127.0.0.1:8765 only. Open http://127.0.0.1:8765/ on the same computer. Do not proxy, expose or deploy this stdlib development server to the internet. If using a remote bench, run locally from an authorized clone instead. The browser widget sends fixed fictional text and can replay its last event. The four /callback/CHANNEL routes accept only the fixed channel_rehearsal.fixture(channel, TEXT) JSON authenticated using the random synthetic process secret. No provider secrets, customer data, real messages, AI calls or external dispatch. The ephemeral private SQLite store persists replay state for the process lifetime; it is removed on normal exit. The worker is synchronous and not suitable for production or load testing. Tests exercise the WSGI request boundary; real browser/HTTP and v15/v16 acceptance remain separate.

## Remaining eight milestones
1. Public messaging callbacks: local HTTP boundary only; dedicated production ingress, verified provider subscriptions, real retention policy and deployment pending.
2. Automatic AI messaging replies: local deterministic fictional reply; existing selected-agent preview not linked to public ingress/outbox; production dispatch pending.
3. Website widget: functional local test widget, not embeddable public chat.
4. Universal SIP/PBX: existing route contract, actual SIP signaling/media interoperability pending.
5. Live calls: existing isolated Twilio proof; live carrier acceptance pending.
6. Continuous voice: improved turn safety; full-duplex stream and interruption pending.
7. Scheduled calls and AI review: existing simulation and manual isolated draft; automatic delivery and review pending.
8. Onboarding and upgrades: existing preflight/fresh install only; commercial self-service and safe automatic upgrade pending.

No new Frappe DocTypes or routes. No production activation, credentials or provider requests. No server deployment.
