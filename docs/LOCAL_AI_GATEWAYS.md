# Local and custom AI bounded voice previews (v0.1.62)

Ollama uses the native /api/chat interface. Custom AI uses a compatible /v1/chat/completions interface. Both use the existing site-local ElevenLabs speech account, English only, one bounded microphone turn. These are paired adapters, not self-contained local speech. Audio and transcript are sent to ElevenLabs; the transcript and saved agent instructions go to the approved gateway. No telephone calls or agent tools are executed.

Network boundary: only exact http://127.0.0.1:<nonprivileged-port> origins approved by the site operator are accepted. No redirects, DNS resolution of user-controlled hostnames, arbitrary remote endpoints, or automatic gateway installation. Operator must deploy a dedicated, isolated gateway or Ollama process and ensure its port and upstream credentials are not shared with unrelated tenants. An HTTP loopback gateway must be trusted; it can forward data upstream. Do not allowlist a generic internal service. No gateway is enabled by default.

During authorized site maintenance, after verifying isolation, the operator sets the site_config.json object abenext_engage_local_ai_gateways with provider names as keys and exact approved origins as values. Example only (choose actual distinct site-controlled ports):

    {"Ollama":"http://127.0.0.1:11434","Custom AI Provider":"http://127.0.0.1:18080"}

In the AI configuration UI the administrator saves the matching endpoint, actual model identifier, and optional API key. Configure ElevenLabs model and voice ID first, and select English on the saved agent. The existing microphone preview site flag and consent remain required. A normal customer cannot approve network origins through the application UI.

This is a development boundary, not general customer self-service endpoint approval. Runtime and gateway provisioning, tenant isolation tests, provider acceptance, and fully local speech remain pending. No live requests or charges were initiated by development.
