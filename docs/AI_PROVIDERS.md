# AI provider selection

Eight choices: OpenAI, Google Gemini, Ollama, Anthropic Claude, Azure OpenAI, Deepgram, ElevenLabs, Custom AI Provider.

Provider selection is saved in the existing singleton ABX Engage AI Settings. Other providers save Not configured for model and voice until an adapter is implemented. Existing OpenAI models and voices stay supported by the isolated runtime configuration, subject to actual account access. The strict OpenAI runtime validator rejects all non-OpenAI preferences; no automatic fallback, credential reuse, network request or live activation.

A free-tier label is not a price guarantee. Local AI requires hardware, speech processing and deployment; telephone usage is billed independently. No new provider credentials collected in this release. Secure browser credential configuration, provider-specific model discovery, actual adapters, account verification and live voice acceptance remain pending. No commercial entitlement changes.

Upgrade the existing singleton schema (backup first) using bench --site SITE reload-doc abx_engage doctype abx_engage_ai_settings; clear caches and coordinate worker reload. Existing OpenAI settings remain valid.

## Gemini account configuration v0.1.44
Google model metadata GET only: https://ai.google.dev/api/models. Model choices are allowlisted, not a guarantee of account availability. Before enabling, confirm trusted HTTPS proxy, CSRF and no request-body logging (including APM); enable administrator site flag abenext_engage_gemini_setup=1. API key stored separately encrypted in site private directory. Save configuration then explicitly Verify AI Connection; no generation, live voice session or billing check. No key in URL or logs. Old unconfigured preference remains readable. Schema reload required. No automatic calls or OpenAI fallback.

## v0.1.46 account profiles
Opt-in flag abenext_engage_ai_profiles=1 after trusted HTTPS/CSRF and no request-body logging checks. Each non-Gemini provider has its own encrypted profile; Gemini retains existing storage. Additional model/voice identifiers manually entered, not validated by runtime. OpenAI, Claude, Deepgram and ElevenLabs fixed-origin metadata reads only. Azure, Ollama and Custom endpoint metadata never contacted. Browser save uses two requests; partial results possible. Existing isolated runtime uses separate credentials, not these profiles. No live routing or commercial entitlement.
