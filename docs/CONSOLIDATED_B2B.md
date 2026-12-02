# Consolidated B2B release acceptance register

This is an incremental development commit, not acceptance of all 17 items. Maintain site-local credentials and data. No commercial or telephone gate change. Master quality standard applies: clean v15/v16 installs, CI, screenshots, backups and targeted patches; no customer bench migrate.

| Item | Current evidence / remaining gate |
|---|---|
| 1 AI adapters | Gemini bounded turn observed on development site. OpenAI, Azure OpenAI and Deepgram bounded turns implemented but provider acceptance pending. Claude and ElevenLabs paired speech pipeline added v0.1.61 (both profiles required, English only, no independent standalone adapter). Ollama and Custom AI paired with ElevenLabs via operator-approved local gateways in v0.1.62; all eight selections have a bounded preview route, actual provider acceptance pending. Deepgram preview English only. Provider acceptance pending. |
| 2 Incoming | Isolated signed inbound proof added v0.1.63; production routing, actual provider and replay acceptance pending. |
| 3 Outgoing | Isolated E1 proof only; explicit approved sandbox test pending. |
| 4 Agent telephone | Common route planning contract and selected-agent route readiness now available; actual provider media bridges and approved consent/limits pending. |
| 5 History | Existing sanitized isolated evidence; common event reducer and isolated direction evidence; production persistence and integration pending. |
| 6 Recording/transcript | Existing isolated artifacts and explicit expired-artifact removal CLI; real recording and retention acceptance pending. |
| 7 Reviews | Existing draft workflow now supports optional terminal isolated Call Log linkage; Selected text-capable agent AI summary draft added v0.1.74; isolated unexpired transcript, explicit authorization and manual outcome/save. Actual provider acceptance and live linkage pending. |
| 8 Commitments/followups | Existing internal workflow plus create-follow-up action from pending commitment; verified live linkage pending. |
| 9 Scheduled calls | Simulation only; no real automatic dialing. |
| 10 Knowledge | Existing offline retrieval plus optional reviewed knowledge excerpt in selected-agent microphone preview. Real grounding acceptance pending. |
| 11 AI chat | Existing isolated test plus selected-agent fictional chat for OpenAI, Claude, Ollama and Custom AI; actual provider and broader text adapter acceptance pending. |
| 12 Usage/cost | Selected-agent test chat token evidence included in authorized usage report; reconciliation and commercial meter pending. |
| 13 Reports | Existing previews; verified live sources pending. |
| 14 Onboarding | Existing preview; permissions and clean-install acceptance pending. |
| 15 Install/upgrade | Fresh test ZIP provisions runtime; existing-site CLI provisioning added; production upgrade/rollback acceptance pending. |
| 16 Continuous voice | Optional bounded prior-two-turn text context in browser; full-duplex continuous streaming and interruption acceptance remain pending. |
| 17 Complete acceptance | v0.1.70 offline CI passed; v0.1.70 CI, v15/v16 installs, browser/provider and sandbox tests pending. |

Existing installed sites, during authorized maintenance after backup, may provision/check the pinned runtime with one command:

    bench --site "$SITE" execute abenext_engage.runtime_setup.ensure --kwargs '{"confirmation":"AUTHORIZE_ENGAGE_RUNTIME_INSTALL"}'

Existing runtime is verified, not replaced. If a new install fails, inspect the incomplete runtime; do not blindly delete or overwrite it. This helper is not a commercial installer or automatic production upgrade.

Owner-requested messaging extension: v0.1.71 adds five channel configuration drafts and offline routing in existing AI Chat. Actual external channel adapters, signatures, replay persistence, concurrent queues, delivery acceptance and public widget remain pending. Existing commercial gates unchanged.

v0.1.72: signed Meta/Telegram message normalization implemented as pure policy, plus durable administrator-only fictional channel exchanges and idempotent event identities. HTTP ingress, actual provider AI dispatch/outbox, public widget and acceptance remain pending.

v0.1.73: bounded parallel fictional AI replies across channel routes (two slots, three turns per conversation, at most eight attempted requests per UTC day and 24 total before operator review). No external dispatch, real customer sessions or commercial meter. Actual concurrency and provider acceptance pending.

v0.1.75: saved messaging accounts have explicit read-only identity checks for four external channels. Instagram Facebook Login only. Website local route check. Delivery, subscriptions, public ingress, customer consent and actual provider acceptance remain pending.

v0.1.76: Telegram and WhatsApp isolated one-shot fixed-text send adapter and existing Chat action; account/recipient allowlist, explicit authorization, persistent attempt reservation. No actual sends during development. Messenger/Instagram delivery, inbound webhooks, public chat, automated replies and production acceptance remain pending.

v0.1.77: Messenger test reply adapter added (isolated, one fixed message), five-channel signed synthetic callback rehearsal in existing Chat, read-only Git upgrade preflight. Instagram requires verified linked Facebook Page binding before send; no live activation. All 12 production milestones are not accepted.

v0.1.78: all four external messaging channels have isolated fixed-text transport implementations; Instagram requires an operator-approved Page linked to the saved IG account. All live provider/recipient acceptance, durable live ingress, automated replies and public widget remain pending.

v0.1.79: five-channel synthetic inbox preview persists bounded metadata and replays, using saved channel/source revisions and local retrieval only. No real callback ingress or automatic provider replies. Public widget and live acceptance remain pending.

v0.1.80: local HTTP transport acceptance harness for signed synthetic callbacks and website test widget, fixed local response, durable replay protection; no public ingress or external AI/delivery. Voice Studio prevents agent/consent switching during an active turn. All remaining live milestones require separate implementation/acceptance.

v0.1.81: reusable RTP audio packet and bounded playout core for static G.711 PCMU/PCMA, selected-agent local media self-test. SIP signaling, negotiated codec/clock, SRTP, real media transport, full-duplex bridge and actual acceptance remain pending. No carrier or AI requests in local test.

v0.1.82: local SDP negotiation and actual bidirectional loopback UDP RTP transport added to selected-route telephone media self-test. Restricts to IPv4 localhost and fixed G.711; not general SDP or SIP interoperability. Live signaling, SRTP, provider media bridge and production acceptance pending.

v0.1.83: synthetic local SIP signaling and registration authentication exercise joins SDP and RTP tests. Closed harness uses a fresh fictional credential, one registration and one dialog, localhost UDP only. External registrar interoperability, TLS/SRTP, general SIP transactions and production provider routing remain pending.

v0.1.84: consolidated test entry points and CLI smoke for installed preview, real loopback HTTP probes, isolated allowlisted SIP TLS connectivity probe. No live registration/dial, provider dispatch, commercial activation or production acceptance. See TESTING_RELEASE.md for deployment and per-milestone gates.
