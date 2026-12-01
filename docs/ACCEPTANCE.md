# Consolidated phase 1–10 readiness v0.1.31

This release adds a development inventory to Setup & Release Readiness, explicit abenext.com E1 page/installer denial, defensive legacy usage parsing, normalized new simulation timestamps and a direct permission probe. Existing old timestamps are not rewritten; process_due still validates actual time before transition. No new schema, public signup, customer portal, commercial licence, subscription or real outbound automation.

On separate empty Frappe-only test site with E1 disabled, after backup and schema verification:

    bench --site "$SITE" execute abenext_engage.integration_check.run --kwargs '{"confirmation":"ISOLATED_EMPTY_TEST_SITE"}'
    bench --site "$SITE" execute abenext_engage.acceptance_check.run --kwargs '{"confirmation":"ISOLATED_EMPTY_TEST_SITE"}'

The second probe calls whitelisted services directly as Guest, and checks page context denial. Optional nonadmin_user argument names an existing fictional test user on that isolated site. These are not actual HTTP, CSRF, resource API, or tenant-isolation tests. Do not run on abenext.com. Review failure output and do not enable production features based on this result. No direct probes run during development.

Remaining acceptance: actual isolated v15/v16 install/recovery, browser and HTTP permissions including non-admin sessions and CSRF, real provider access and approved E1 bilingual call, audio consent and private retention, scheduler execution and delivery integration, PDF parser and live chat, complete provider usage reconciliation. Customer account, portal, roles and tenant isolation need approved architecture and implementation; no multi-tenant access is introduced. Master licensing v1 does not grant Engage entitlements. Do not modify Server or issue invoices until approved contract and billing fixes are verified. All provider flags remain disabled by default.
