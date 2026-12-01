# Integration phase 3 — AI configuration (v0.1.24)

New singleton ABX Engage AI Settings and /engage_ai_settings. Administrator may save non-secret model/voice configuration on preview sites. The model and voice allowlist matches existing E1 proof options, not a comprehensive catalogue. No voice samples, audio, generation, or automatic use of saved settings in E1. OpenAI Realtime configuration follows https://developers.openai.com/api/reference/resources/realtime/client-events and https://developers.openai.com/api/docs/guides/realtime-conversations . A session.updated event must confirm requested model, voice and PCMU formats and disabled turn detection; strict comparison can reject aliases or changed server representations safely.

On a separate authorized Frappe-only test site with existing encryption key, private runtime from docs/E1.md, E1 flag disabled, enable abenext_engage_provider_test integer 1. Configure dedicated test key privately via masked terminal:

    bench --site "$SITE" execute abenext_engage.ai_credentials.configure --kwargs '{"confirmation":"ISOLATED_AI_TEST_CREDENTIALS"}'

Never put keys in chat, Git, browser requests, or command arguments. Encrypted 0600 private file shares the E1 operation lock. UI shows configured status only. Save model/voice, explicitly authorize Test AI Connection. A bounded private subprocess sends only session.update to fixed OpenAI WebSocket endpoint (no proxy/redirect, TLS, no audio or response request). Key is passed in stdin; no raw provider output is shown. Provider terms apply; no cost or real voice quality verification. No network was called during development. No new commercial entitlement.

Cleanup:

    bench --site "$SITE" execute abenext_engage.ai_credentials.clear --kwargs '{"confirmation":"REMOVE_ISOLATED_AI_TEST_CREDENTIALS"}'
    bench --site "$SITE" set-config abenext_engage_provider_test 0 --parse

Revoke/rotate the test key separately if needed. Backup ciphertext may remain. Actual runtime compatibility, DB/browser permissions and provider session test pending. Reload abx_engage_ai_settings after backup. Mixed abenext.com is offline only. The E1 proof config and live gate remain separate.
