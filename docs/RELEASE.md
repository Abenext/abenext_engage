# E1 internal development package (not accepted release)

Build from GitHub commit only. Git clone over SSH or HTTPS with approved credentials, then from repository root run:
    python release/build.py --ref HEAD --output dist

The offline workflow publishes the ZIP and its SHA-256 as an Actions artifact after offline tests. Extract the outer Actions artifact locally; upload only the executable inner ZIP to bench/apps. Read the commit from the workflow run or MANIFEST.json. Never use a digest supplied by the uploaded archive alone.

Fresh isolated Frappe-only bench/site, no existing Engage source, no ERPNext or other apps on target. Do not run on customer production. Test prerequisites: Linux, bench CLI, Python venv support, working package registry, backups, disk capacity. v15/v16 supported targets but actual clean installs pending. If the app was already cloned with bench get-app, don't overwrite or delete it: use separate isolated bench. Installer does not create a git checkout; repository remains authoritative; upgrade tooling is deferred.

    cd ~/frappe-bench
    read -rp 'Isolated site: ' SITE
    read -rp 'Committed SHA: ' COMMIT
    read -rp 'Published ZIP SHA256: ' SHA
    python3 apps/Abenext_Engage_E1_v0.1.20.zip --bench "$PWD" --site "$SITE" --commit "$COMMIT" --sha256 "$SHA" --check
    python3 apps/Abenext_Engage_E1_v0.1.20.zip --bench "$PWD" --site "$SITE" --commit "$COMMIT" --sha256 "$SHA" --confirm-isolated-test

On success the exact ZIP and unique extraction directory are removed; backup and journal stay. Check list-apps and proof.verify, then /engage over authenticated HTTP. HTTP screenshots and live call are separate acceptance checks.

Failure: stop. Read private/engage-install-*/journal.txt and commands.log from the exact run. Do not rerun blindly. Archive and recovery materials remain. For isolated fresh-site rollback, restore the verified pre-install DB AND private/public files from the backup, restore site_config and apps.txt only if no unrelated changes since backup, uninstall the editable package from bench env, move the exact newly added app and site-private venv to a recovery directory (never remove pre-existing source). Rebuild assets and clear cache on isolated bench. Verify original installed apps and file counts. If any uncertainty, recover into a separate test site instead. No automated database rollback or customer upgrade support yet. Verify recovery idempotence on test bench before commercial release.

No production deployment or live call until separately authorized. No license terms finalized. 
