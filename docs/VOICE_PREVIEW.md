# Integration phase 4 — voice lab (v0.1.25)

Voice Studio provides browser-local microphone capture (maximum eight seconds, permission prompt, optional meter, manual playback/discard, stop tracks on completion/pagehide). No upload or app persistence of microphone samples. HTTPS and browser support required. Use your own fictional speech. Local device test does not require a provider key.

External AI test: two fixed fictional text inputs in one OpenAI Realtime WebSocket session, English or Urdu, selected model/voice from saved AI Settings, PCM24k output returned as two bounded WAV clips for browser playback. No arbitrary user text, microphone transfer, agent instructions, transcription storage, calls or automatic retries. It is scripted continuity testing, not real-time microphone conversation or full duplex. Audio generation can incur charges. Strict session acknowledgment and completed response IDs required. Protocol: https://developers.openai.com/api/docs/guides/realtime-conversations . Human evaluation of audio, recall and language is separate. Not a guarantee of provider privacy/retention; use only fictional content.

Separate isolated Frappe-only site, E1 flag disabled, existing dedicated test key and private runtime from AI_TEST.md. Explicitly approve budget, then:

    bench --site "$SITE" set-config abenext_engage_audio_preview 1 --parse
    bench --site "$SITE" execute abenext_engage.voice_preview_api.arm --kwargs '{"confirmation":"ARM_ONE_SYNTHETIC_AUDIO_TEST"}'

Requires provider test flag already enabled. Arm file 0600, expires in ten minutes, consumed before external request; if expired disarm before rearming. Use Voice Studio, choose language, authorize charges, run. If failure or uncertainty reconcile account charges before rearming. No live requests executed during development.

    bench --site "$SITE" execute abenext_engage.voice_preview_api.disarm --kwargs '{"confirmation":"DISARM_SYNTHETIC_AUDIO_TEST"}'
    bench --site "$SITE" set-config abenext_engage_audio_preview 0 --parse

Do not enable on abenext.com. No database schema change. Actual mic/browser, runtime, HTTP security, provider playback and real speech-to-speech integration remain pending. No customer audio in this test.
