# Common voice verification v0.1.66

Same Voice Providers popup and Save Configuration workflow. For saved Telnyx Voice API connections, use the Call Control application ID and API key; for Plivo use the Auth ID and Auth Token. Official fixed HTTPS origins only (blank draft endpoint accepted). Verify Connection performs a read-only metadata check with explicit authorization. No number purchase, provisioning, webhook modification, dialing or media. No durable verification claim is stored; the result is for that request only. Twilio retains its existing account and number verification. All other connections retain local storage checks with explicit unverified status.

References:
- https://developers.telnyx.com/api-reference/call-control-applications/retrieve-a-call-control-application
- https://www.plivo.com/docs/account/api/account

Actual provider testing, SIP/PBX runtime, remaining adapters, signature and replay acceptance, number verification and live call acceptance remain pending. No new page or schema.
