# Integration phase 1 — v0.1.22

E1–E6 offline development is committed. E6 CI passed, but this does not prove an installed site works. First upgrade the existing preview with backup, then run `bench --site abenext.com execute abenext_engage.release_check.verify` (read-only structural check). Do not use fictional smoke-test inserts on the existing website.

For database integration testing, use a separate **empty isolated Frappe-only** test site with abenext_engage installed, E1 test flag disabled, Administrator, and no existing Engage records except singleton settings. On that site only:

    bench --site "$SITE" execute abenext_engage.integration_check.run --kwargs '{"confirmation":"ISOLATED_EMPTY_TEST_SITE"}'

The test directly invokes application services, creates fictional provider/agent/contact/review/commitment/followup/rule/knowledge/chat/plan records, checks reads and queue results, verifies guest denial for selected APIs, then rolls back the database transaction and checks all normal tables are empty. No calls, credentials, external messages, live AI, licensing writes, or commercial billing. Dedicated disposable site required even though rollback is expected; if rollback fails or an unexpected side effect occurs, stop and inspect or discard the test site. This is not an HTTP, CSRF, concurrency, retention, recovery, v15/v16 acceptance, or live voice test. Run on separate v15 and v16 benches and save results. No test site has been accessed by this release work.

Time compatibility: normalize Python time/timedelta and unpadded MariaDB hour values to HH:MM:SS for E2 validation and UI reads. Shared parser used by E3 queue. No schema change.

Next live integration gate: follow docs/E1.md on an authorized isolated site after structural and database tests. Existing Abenext Server contract still lacks Engage entitlement; no commercial access bypass.
