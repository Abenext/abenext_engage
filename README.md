# Abenext Engage

Private, internal development only. Frozen scope: Engage development handoff v1.1.
App: `abenext_engage`, route: `/engage`. Frappe only.

Current milestone: E1 real voice proof. Not a commercial release. Twilio Voice and OpenAI Realtime are the first candidate pair; actual account access, model availability, country eligibility, bilingual quality, latency and cost have not been established. No live customer data or production deployment. No ERPNext, Connect, CRM or Studio dependency.

See [E1 guide](docs/E1.md), [tracker](docs/TRACKER.md) and [platform](https://github.com/Abenext/abenext-platform). The existing licensing v1 contract does not grant Engage entitlements. Test adapter only; production is denied.

Run offline tests with `python -m unittest discover -s tests -v`. Release tooling must package only committed source; see the tracker. Owner approval and clean Frappe v15/v16 installation, live proof, CI and screenshots are required before milestone acceptance.

The Administrator may view the read-only development status at `/engage` on a site with other apps installed. E1 provider execution and access to test evidence remain restricted to an explicitly enabled isolated Frappe-only site. Co-installation does not authorize live calls.

E1 no-dial provider preflight is available via the isolated-site administrator CLI; see docs/E1.md. No production calls enabled.
