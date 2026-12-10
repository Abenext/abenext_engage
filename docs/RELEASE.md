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
