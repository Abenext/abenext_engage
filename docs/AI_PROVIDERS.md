# AI provider selection

Eight choices: OpenAI, Google Gemini, Ollama, Anthropic Claude, Azure OpenAI, Deepgram, ElevenLabs, Custom AI Provider.

Provider selection is saved in the existing singleton ABX Engage AI Settings. Other providers save Not configured for model and voice until an adapter is implemented. Existing OpenAI models and voices stay supported by the isolated runtime configuration, subject to actual account access. The strict OpenAI runtime validator rejects all non-OpenAI preferences; no automatic fallback, credential reuse, network request or live activation.

A free-tier label is not a price guarantee. Local AI requires hardware, speech processing and deployment; telephone usage is billed independently. No new provider credentials collected in this release. Secure browser credential configuration, provider-specific model discovery, actual adapters, account verification and live voice acceptance remain pending. No commercial entitlement changes.

Upgrade the existing singleton schema (backup first) using bench --site SITE reload-doc abx_engage doctype abx_engage_ai_settings; clear caches and coordinate worker reload. Existing OpenAI settings remain valid.
