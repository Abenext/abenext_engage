# E1–E6 internal development package (not accepted commercial release)

Build from GitHub commit only. Git clone over SSH or HTTPS with approved credentials, then from repository root run:
    python release/build.py --ref HEAD --output dist

The offline workflow publishes the ZIP and its SHA-256 as an Actions artifact after offline tests. Extract the outer Actions artifact locally; upload only the executable inner ZIP to bench/apps. Read the commit from the workflow run or MANIFEST.json. Never use a digest supplied by the uploaded archive alone.

Fresh isolated Frappe-only bench/site, no existing Engage source, no ERPNext or other apps on target. Do not run on customer production. Test prerequisites: Linux, bench CLI, Python venv support, working package registry, backups, disk capacity. v15/v16 supported targets but actual clean installs pending. If the app was already cloned with bench get-app, don't overwrite or delete it: use separate isolated bench. Installer does not create a git checkout; repository remains authoritative; upgrade tooling is deferred.

    cd ~/frappe-bench
    read -rp 'Isolated site: ' SITE
    read -rp 'Committed SHA: ' COMMIT
    read -rp 'Published ZIP SHA256: ' SHA
    python3 apps/Abenext_Engage_Dev_v0.1.142.zip --bench "$PWD" --site "$SITE" --commit "$COMMIT" --sha256 "$SHA" --check
    python3 apps/Abenext_Engage_Dev_v0.1.142.zip --bench "$PWD" --site "$SITE" --commit "$COMMIT" --sha256 "$SHA" --confirm-isolated-test

On success the exact ZIP and unique extraction directory are removed; backup and journal stay. Check list-apps and abenext_engage.release_check.verify, then /engage over authenticated HTTP. HTTP screenshots and live call are separate acceptance checks. The installer explicitly leaves the E1 test flag disabled. An authorized isolated test operator must follow docs/E1.md to enable it later.

Failure: stop. Read private/engage-install-*/journal.txt and commands.log from the exact run. Do not rerun blindly. Archive and recovery materials remain. For isolated fresh-site rollback, restore the verified pre-install DB AND private/public files from the backup, restore site_config and apps.txt only if no unrelated changes since backup, uninstall the editable package from bench env, move the exact newly added app and site-private venv to a recovery directory (never remove pre-existing source). Rebuild assets and clear cache on isolated bench. Verify original installed apps and file counts. If any uncertainty, recover into a separate test site instead. No automated database rollback or customer upgrade support yet. Verify recovery idempotence on test bench before commercial release.

No production deployment or live call until separately authorized. No license terms finalized. 

Install now initializes missing site encryption via Frappe before_install hook and checks after install before ZIP cleanup. Existing keys preserved; missing key with encrypted data stops installation. Backup and quiescent site required. Existing installations may run authorized install_setup.ensure_ready maintenance CLI after backup. See docs/KNOWN_ISSUES.md. No customer production upgrade or commercial activation.

## v0.1.95 client preview and existing-site maintenance

Fresh preview ZIP uses the same manifest/checksum and backup protections. On a dedicated maintenance bench, add `--confirm-client-preview` instead of `--confirm-isolated-test` to the exact versioned ZIP command; use the same mode with `--check`. No existing source or app registration is overwritten. Mixed target site support is preview-only and unaccepted; check route collisions with all other apps before installation. Existing `abenext.com` ZIP restriction remains. On success ZIP is deleted. Existing Git checkout: during authorized bench-wide maintenance, after a verified fast-forward pull, run `python3 apps/abenext_engage/release/maintain.py --bench "$PWD" --site SITE --commit "$(git -C apps/abenext_engage rev-parse HEAD)" --confirm-maintenance`. Optional `--enable-client-preview` enables only existing consent-based preview and setup flags. No schema migrations performed; schema mismatch fails structural verification. Do not run on a shared bench without coordinating all sites; build and restart are bench-wide. Backups retained on failure; no automatic rollback. In Voice Studio click Run GUI Checks. Browser DOM and layout tests are read-only, not full browser automation or live acceptance. Actual client installation, licensed commercial activation, and live provider testing remain pending.

## Fresh preview installer verification

The installer initializes the site-private artifact encryption key with the existing storage maintenance command (preserving an existing key and refusing missing-key ledger recovery). It runs the offline Python suite using the site-private runtime with Jinja2, not the shared Frappe Python environment, and runs both existing Node functional checks before cleanup. These are not live provider or browser acceptance tests. The media service and reverse proxy remain separate privileged installation steps. The installer does not activate calling, message dispatch, or a commercial license.


## Consolidated staging checks (not production acceptance)

Use a separate existing Frappe-only staging bench/site. Rebuild and verify the ZIP from the exact committed revision. Copy it to that bench's apps directory and pass the independently verified checksum and commit. Run the installer with `--check --confirm-isolated-test` first. Add `--stage-media-port PORT` to the explicitly authorized fresh installation to start a temporary locked loopback service, reject unsigned webhooks and media connections, and stop the listener. The recovery directory contains a generated central-only standby Supervisor program and exact Nginx locations. A privileged administrator must review/install them for the exact staging vhost; the installer does not write system configuration or enable calls.

For a configured staging central license, run `bench --site SITE execute abenext_engage.engage_license_api.staging_grant_check --kwargs '{"confirmation":"VERIFY_STAGING_CENTRAL_GRANT"}'`. The staging site must have the trusted central origin, public verification key, stored staging license credentials, and the grant-check flag. Never copy production secrets to a test site. This checks a real short-lived signed synthetic-route grant and rejects over-limit settings locally; it does not activate an agent. Separately verify denied, expired, suspended and wrong-site licenses against the staging issuer.

Public voice search is disabled by default. The separate central public-only route uses the provider's Google Search tool on supported Live models, with a distinct digest and caller disclosure. It deliberately omits saved greeting/instructions and excludes private knowledge, artifacts, commitments, local-owner and callback routes. Provider acceptance, source evidence, data-handling behavior and cost limits require real staging review. Do not enable it until independently accepted. Prompt restrictions are not a guarantee that callers will never disclose private data.

WhatsApp staging supports a single authenticated recent incoming text from an explicitly approved private test recipient. Place the exact signed callback as a JSON envelope with `raw_b64` and `signature` in the staging site's private `engage-whatsapp-inbound.json` (owner only, mode 0600). The existing isolated send-test gate must permit WhatsApp. Invoke `abenext_engage.chat_channel_api.staging_whatsapp_reply` with confirmation `REVIEW_SIGNED_WHATSAPP_REPLY` to inspect the exact answer and recipient. Only after confirming permission and charges, pass the returned approval_digest and confirmation `SEND_SIGNED_WHATSAPP_REPLY`. The source must be reviewed, the account verified, and the signed message within a conservative reply window. The existing durable budget prevents retry of an uncertain event. This is an operator-approved staging path, not public webhook registration, automatic replies, or a commercial messaging entitlement.


## Standard Bench installation preparation

For a fresh explicitly authorized site installation, Frappe's existing `before_install` hook now prepares the pinned site-private media runtime, preserves or initializes the site encryption key and prepares the artifact key. It checks exact runtime dependency versions and pip consistency; repeated preparation reuses a compatible runtime. Failures stop installation rather than enabling a partial runtime. No web request may install packages. This removes the separate runtime/key maintenance commands for a normal successful installation. It does not automatically grant commercial entitlement, provision root-managed Supervisor/Nginx services, or enable calls/messages. Use the Administrator onboarding page for consent-based configuration. Shared-bench installation still requires backup and an authorized maintenance window; fresh mixed-site acceptance remains pending.


## Update Center

Administrator Setup & Readiness compares the rendered workspace version and public asset fingerprint with the running server. Asset URLs include the fingerprint; onboarding refreshes a mismatch once per observed version pair. A manual refresh and non-secret support report are available. GitHub release discovery uses a fixed HTTPS public endpoint cached for five minutes. A published release is not a deployment authorization. The browser cannot pull code, migrate, install packages, or restart workers. Authorized maintenance must back up affected sites and coordinate shared-bench impact. Existing CLI maintenance does not implement a complete multi-site transactional update or rollback. No automatic deployment or recovery is claimed.

### Simplified Voice Studio and Update Center

The normal Voice Studio shows agent selection, local microphone/speaker, microphone conversation, call policy and incoming/outgoing testing. Read-only GUI checks, route readiness and supported local synthetic media tests run automatically; no paid AI request, microphone permission, live dispatch, policy save or license approval is automated. Technical diagnostics and explicit licensed-route review remain available to Administrator via the licensing page or /engage_studio?diagnostics=1. A browser asset mismatch can refresh once before interaction; an ongoing mismatch is surfaced in System Health. Setup & Readiness checks the latest published GitHub release automatically and provides a non-secret support report. Published software installation, shared-bench backup/recovery, privileged media service provisioning and actual authorization are still operator-managed; no unreviewed remote code execution is provided by the browser.
