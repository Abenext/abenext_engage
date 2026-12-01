# Twilio account configuration v0.1.35

Administrator-only opt-in browser configuration for saved Twilio Voice API records. Separate encrypted private credential file, not E1 runtime config. No actual dialing, number ownership verification, commercial entitlement, agent routing, or OpenAI connection. Existing isolated gates unchanged.

Before enabling: ensure HTTPS, trusted proxy strips untrusted forwarding headers, CSRF enabled, existing site encryption key and restricted private directory. Disable request-body logging at proxy, Frappe, APM and error monitoring; confirm credentials are not captured. Use dedicated restricted account/subaccount and rotate if any exposure. Browser sends credentials in POST JSON only. No URL or response secret. Account SID/number masked. On administrator-approved site:

    bench --site abenext.com set-config abenext_engage_twilio_setup 1 --parse

Open saved Twilio connection, enter SID, token and authorized E.164 number; verify account access explicitly. No number ownership assertion. Remove credentials using UI before disabling flag; ensure authorized backups and retention. Actual Frappe browser/CSRF, encrypted storage and account verification pending. Do not use before transport/logging controls are confirmed.

From v0.1.42, enter provider details and authorized account credentials together and click Save Configuration once. Existing credentials are preserved with all three fields blank; to replace enter all three and confirm consent. Metadata and credentials are saved using separate protected APIs. If credential save fails after metadata succeeds, the popup retains the saved record ID and reports the partial outcome. This is not an atomic transaction. Account verification is separate and no calls are initiated.
