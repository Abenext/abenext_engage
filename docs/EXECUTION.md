# Integration phase 7 — persisted simulation execution (v0.1.28)

New ABX Engage Execution DocType and Execution Monitor. One deterministic job per follow-up/rule pair, including terminal jobs; duplicate enqueue returns existing record. No reset/reopen and no automatic bulk enqueue. Initial due time calculated by E3, persisted in UTC. Up to 50 due jobs per batch, shared site lock, source revision checks before processing and outcome recording, current contact/commitment eligibility checks. Manual simulated callback outcome required; only No answer or Busy may schedule bounded retries. Reminder completes as internal simulation only. No carrier, messaging, email, customer delivery, follow-up state change, external adapter or live dispatch. Source revisions block jobs rather than silently reschedule. No claim of concurrency safety against unrelated edits outside this service.

Administrator-only on separate isolated Frappe-only site with E1 disabled; integer abenext_engage_execution_test=1 required. Do not enable on abenext.com. Reload schema and verify; enable on explicitly authorized test site only. Create fictional follow-up and rule, enqueue through UI, process due simulations manually, record outcome or cancel. Scheduler hook declared every minute but actual registration requires normal isolated-site migrate and scheduler enable under operator approval; never migrate shared website just for this hook. If worker user is not Administrator hook returns without processing. Test worker behavior and concurrent duplicate enqueue before acceptance. No scheduler enabled or run by this development turn. Explicit DB commits under lock mean this module must not be invoked from rollback smoke test. Use disposable test site and verify state transitions and source edits. All timestamps are UTC strings, normalized for new records. UI first 100 jobs/sources, batch bounded. Actual scheduler, DB, HTTP and production authorization tests pending.

    bench --site "$SITE" set-config abenext_engage_execution_test 1 --parse

Disable after test:

    bench --site "$SITE" set-config abenext_engage_execution_test 0 --parse

No license or provider gate bypass. Existing master contract lacks commercial Engage entitlement. Live automated callbacks and reminders remain pending accepted provider integration and commercial authorization.
