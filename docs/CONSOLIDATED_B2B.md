# Consolidated B2B release acceptance register

This is an incremental development commit, not acceptance of all 17 items. Maintain site-local credentials and data. No commercial or telephone gate change. Master quality standard applies: clean v15/v16 installs, CI, screenshots, backups and targeted patches; no customer bench migrate.

| Item | Current evidence / remaining gate |
|---|---|
| 1 AI adapters | Gemini bounded turn observed on development site. OpenAI, Azure OpenAI and Deepgram bounded turns implemented but provider acceptance pending. Claude and ElevenLabs paired speech pipeline added v0.1.61 (both profiles required, English only, no independent standalone adapter). Ollama and Custom AI paired with ElevenLabs via operator-approved local gateways in v0.1.62; all eight selections have a bounded preview route, actual provider acceptance pending. Deepgram preview English only. Provider acceptance pending. |
| 2 Incoming | Isolated signed inbound proof added v0.1.63; production routing, actual provider and replay acceptance pending. |
| 3 Outgoing | Isolated E1 proof only; explicit approved sandbox test pending. |
| 4 Agent telephone | Common route planning contract added v0.1.67; actual provider media bridges and approved consent/limits pending. |
| 5 History | Existing sanitized isolated evidence; common event reducer added v0.1.67, persistence and production integration pending. |
| 6 Recording/transcript | Existing isolated artifacts; consent, storage, retention and acceptance pending. |
| 7 Reviews | Existing draft workflow; approved live evidence linkage pending. |
| 8 Commitments/followups | Existing offline workflows; verified live linkage pending. |
| 9 Scheduled calls | Simulation only; no real automatic dialing. |
| 10 Knowledge | Existing offline retrieval; agent/provider context integration pending. |
| 11 AI chat | Existing isolated test; site-local provider routing pending. |
| 12 Usage/cost | Reconciliation pending; no fabricated charges or commercial meter. |
| 13 Reports | Existing previews; verified live sources pending. |
| 14 Onboarding | Existing preview; permissions and clean-install acceptance pending. |
| 15 Install/upgrade | Fresh test ZIP provisions runtime; existing-site CLI provisioning added; production upgrade/rollback acceptance pending. |
| 16 Continuous voice | Deferred to final stage by owner; bounded independent turns only. |
| 17 Complete acceptance | CI, v15/v16 installs, browser/provider and sandbox tests pending. |

Existing installed sites, during authorized maintenance after backup, may provision/check the pinned runtime with one command:

    bench --site "$SITE" execute abenext_engage.runtime_setup.ensure --kwargs '{"confirmation":"AUTHORIZE_ENGAGE_RUNTIME_INSTALL"}'

Existing runtime is verified, not replaced. If a new install fails, inspect the incomplete runtime; do not blindly delete or overwrite it. This helper is not a commercial installer or automatic production upgrade.
