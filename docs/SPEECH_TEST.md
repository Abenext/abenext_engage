# Integration phase 5 — isolated speech-to-speech lab v0.1.26

Browser microphone capture PCM24k mono streamed over a loopback WebSocket via SSH tunnel to dedicated private Python runtime; forwards only bounded audio append/commit/response.create events to fixed OpenAI Realtime endpoint. Selected saved model/voice, chosen Urdu or English. Three manual turns maximum, eight seconds input and fifteen seconds output per turn, 90-second relay deadline, one authorization, no reconnect. Output streamed to browser speaker as chunks; measured relay commit-to-first-provider-audio latency (not end-to-end perceived latency). Explicit Interrupt & end stops local audio and requests response.cancel if responding; closes session instead of continuing with unheard conversation history. No automatic VAD or true full-duplex barge-in. No app recordings or transcripts intentionally written; provider retention and charges apply. Real browser and provider acceptance pending. ScriptProcessor is a prototype compatibility choice; browser AudioWorklet upgrade pending.

On a separate isolated Frappe-only test site with dedicated key, existing private venv, provider_test flag integer 1 and E1 flag disabled (see AI_TEST.md), approve budget and your own fictional speech transfer. Do not use abenext.com or public proxy. In a separate local terminal, establish SSH local forwarding to server loopback (replace SSH host with your actual authorized server):

    ssh -N -L 127.0.0.1:8766:127.0.0.1:8766 frappe@YOUR_SERVER

On the isolated server terminal:

    bench --site "$SITE" set-config abenext_engage_speech_test 1 --parse
    bench --site "$SITE" execute abenext_engage.speech_test.run --kwargs '{"language":"Urdu","confirmation":"AUTHORIZED_ISOLATED_SPEECH_TEST"}'

Open the temporary loopback URL printed by the command on your local browser. Do not share it. One token is accepted once; explicit browser consent required; exact Host and Origin; fixed provider endpoint without proxy/redirect. The private key is only passed to subprocess stdin, never browser. Use headphones, speak fictional test code, send turn, wait for playback then ask recall question. Verify actual language, clarity, recall, latency and manual cancellation. If failure/uncertainty, reconcile provider charges before any new run. Stop the tunnel and disable flag after test:

    bench --site "$SITE" set-config abenext_engage_speech_test 0 --parse

No public web endpoint, new schema, actual telephone calls or commercial activation. No live session initiated during development. Actual browser, network and installed-runtime checks remain pending. Phase 4 CI failed on stale text assertion after intended microphone UI change; corrected in v0.1.26. Structural check on existing site v0.1.25 passed 13 DocTypes/21 templates per operator output.
