# Engage licensing v2 acceptance

## Evidence and boundaries

The 2026-12-13 client test on erp.abenext.com at e0882b7 reported 408 passing automated tests (including 13 licensing tests), active activation, local offline simulation, simulated document guard isolation, and manual status checks. These are not live suspension, renewal or provider acceptance. Desk workspace commit 1295107 passed CI and was installed; browser navigation still needs verification.

The central issuer is abenext.com. Do not deploy or modify it from Engage maintenance, merge Server PR #12, change the existing active installation, or enable paid providers. Use a dedicated authorized disposable installation/licence for destructive scenarios. Do not clone production credentials, alter the system clock, expose activation codes, or retry uncertain provider operations.

## Existing client checks

From the bench hosting erp.abenext.com, verify the exact installed revision, clean source, and current status:
    
    git -C apps/abenext_engage rev-parse HEAD
    bench --site erp.abenext.com execute abenext_engage.engage_license_api.v2_status
    bench --site erp.abenext.com execute abenext_engage.live_operator_api.runtime_state

Open /app/abenext-engage as Administrator and verify both dashboard and licensing links. Verify other apps remain accessible. In MariaDB inspect Scheduled Job Type and Scheduled Job Log for the Engage refresh and reconciliation methods; a last_execution timestamp alone does not prove success. Do not change the scheduler frequency to accelerate acceptance.

Use Check License in the licensing page for an explicit forced refresh (or refresh_v2 with force=True on an authorized CLI). The ordinary refresh_v2 call can return the cached entitlement without contacting the issuer, and even forced refresh preserves cached state on failure. Record independent issuer request evidence or a verified newly issued entitlement timestamp before declaring network refresh successful. Never print the entire signed payload or local credential state.

## Controlled issuer scenarios

Coordinate with the central administrator and use a separate test installation. Capture sanitized before/after states and server-side audit references.

- Activate a hostname-bound code; verify correct site and product, reject a mismatched site/product, and verify single-use behavior. URL normalization belongs to the issuer.
- Verify fresh signed active entitlement; simulate transport unavailability without changing system networking; verify expiry, grace, renewal, suspension and revocation using authorized issuer scenarios. Verify a new entitlement's revocation epoch and read-only isolation. Restore only through authorized issuer renewal.
- Verify existing records remain readable and writes are blocked when read-only. Check both RPC and document enforcement; check unrelated apps independently.
- With separately approved synthetic test quota, reserve a grant using a unique stable operation ID and synthetic digests, never invoke any provider, and settle unused. Verify released reservation and zero charged units. Repeat the settlement idempotently.
- On disposable test quota only, coordinate expired-grant replacement, mismatched scope/payload denial, duplicate claim denial, used/unknown settlement and reconciliation, quota exhaustion and revocation. A simulated used settlement can consume test quota; do not run against customer balances. Never report fictitious production usage. Verify actual server ledger evidence and restore/close test reservations through authorized settlement.

## Release gates

Build a ZIP from the exact CI-passed commit and verify its independent published SHA-256. Follow RELEASE.md for isolated Frappe v15 and v16 installs, backup and recovery verification. Confirm Administrator browser navigation and permissions, scheduler registration, activation and no paid dispatch. Mixed-site compatibility must be tested separately. Actual AI/call/message acceptance requires separate owner permission and approved provider cost limits after basic licensing acceptance. Record failures and evidence; do not label a development ZIP as a commercial release until all required gates pass.
