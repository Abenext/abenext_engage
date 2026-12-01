# Isolated inbound telephone proof v0.1.63

This adds one incoming-call test using the existing E1 OpenAI media relay. No commercial activation, mixed-site runtime or general routing. Never run on abenext.com. Existing outbound proof remains available. Both share the same durable one-attempt-per-site Call Log gate; use a separate clean isolated test site to test each direction. Obtain owner and caller consent, recording/retention consent if enabled, spend approval and authorized test numbers. Use the dedicated private E1 configuration described in docs/E1.md, with additional inbound_authorized: true. from_number is the Twilio number, to_number is the authorized test caller.

Operator configures the dedicated test HTTPS proxy to forward POST /engage-e1/incoming to the same loopback runtime as /engage-e1/media and /engage-e1/health. Disable access logs for these paths. Set the dedicated Twilio test number's incoming voice webhook to the exact HTTPS origin plus /engage-e1/incoming, POST, no query string. No production number changes.

After preflight, on the isolated site only:

    bench --site "$SITE" execute abenext_engage.proof.incoming --kwargs '{"confirmation":"AUTHORIZE_ISOLATED_INBOUND_TEST"}'

After runtime preflight there is one 60-second intake window. Call only from the authorized test caller. The signed form must match account, direction, caller and destination. Duplicate or unauthorized requests are refused. A valid call consumes the reservation before receiving TwiML; the separate media signature and one-time nonce are required before audio relay. No outbound dial is placed by this mode. Carrier call termination/reconciliation still requires operator oversight; configure carrier-side spending safeguards. Do not retry uncertain outcomes. If startup or acceptance fails, disable the webhook and reconcile through Twilio console.

Existing Call Log, technical metrics, private transcript and optional consent-controlled recording evidence are reused. No new DocTypes or schema changes. Provider test, actual HTTPS routing, signature and replay verification, timeout behavior, audio quality, billing, and CI acceptance remain pending. Restore the dedicated test number's previous webhook and disable test authorization afterwards.

Reference: https://www.twilio.com/docs/usage/webhooks/webhooks-security and https://www.twilio.com/docs/voice/twiml .
