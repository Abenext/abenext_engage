# Integration phase 2 — isolated provider account test (v0.1.23)

Twilio is the first proof adapter, not a selected commercial carrier. The official account metadata endpoint is https://www.twilio.com/docs/iam/api/account . Only a GET to api.twilio.com for the validated Account SID, with TLS certificate verification, no redirects/proxy, 10-second socket timeout and bounded response. No call, message, AI session, arbitrary user URL, number capability verification or license activation. Output is sanitized and not persisted as verified live evidence.

Use a **separate Frappe-only test site** with explicit authorization for a dedicated test account, E1 flag disabled and an existing protected Frappe encryption key. Do not enable on abenext.com. In the test site UI save a Twilio Voice API draft. Reopen it and copy the provider ID from the credential section after enabling the flag:

    bench --site "$SITE" set-config abenext_engage_provider_test 1 --parse

Enter the ID (not secrets) in the command; enter credentials interactively when prompted, never in shell arguments, GitHub, browser input or chat:

    bench --site "$SITE" execute abenext_engage.provider_credentials.configure --kwargs '{"name":"REPLACE_WITH_PROVIDER_ID","confirmation":"ISOLATED_TEST_CREDENTIALS"}'

The CLI encrypts the pair using the existing site encryption key and stores a private 0600 file tied to the record ID. File writes are atomic and share the E1 operation lock. Never expose the private directory or the encryption key. Backup/restore of encrypted files and key is an operator responsibility. No HTTP endpoint accepts or reveals secrets. UI shows existence only, then the explicitly authorized Test Account Access action returns a sanitized result. Other provider choices remain metadata-only. Test account credentials with unsupported endpoint permissions may not pass the account read.

Remove credentials from the isolated site when finished (revocation/rotation at Twilio is separate; backups may still contain ciphertext):

    bench --site "$SITE" execute abenext_engage.provider_credentials.clear --kwargs '{"name":"REPLACE_WITH_PROVIDER_ID","confirmation":"REMOVE_ISOLATED_TEST_CREDENTIALS"}'
    bench --site "$SITE" set-config abenext_engage_provider_test 0 --parse

If the record was deleted, use the original ID for removal. Do not delete the shared operation lock. Keep provider flag disabled before E1 voice proof; these credentials are **not** imported into the existing E1 media config. Browser secret entry, secure production key management, SIP/other carrier adapters, OpenAI integration, actual account test, HTTP security and isolated DB tests remain pending. Unit tests mock network only. No live request made in this development turn. No schema change.
