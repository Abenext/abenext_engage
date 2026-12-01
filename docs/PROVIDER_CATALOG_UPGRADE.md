# Provider catalog v0.1.64

34 options, including the existing Custom SIP / PBX and Other. New entries are draft preferences, not live routes. The canonical directory, generated workspace catalog, and both DocType select fields are synchronized. Existing provider names remain unchanged.

On an authorized existing development site, back up with files, deploy the committed source, reload only the two changed DocTypes, build assets, clear caches, and coordinate worker reload. No bench migrate.

    bench --site "$SITE" backup --with-files
    bench --site "$SITE" execute frappe.reload_doc --args '["abx_engage","doctype","abx_engage_agent"]'
    bench --site "$SITE" execute frappe.reload_doc --args '["abx_engage","doctype","abx_engage_voice_provider"]'
    bench build --app abenext_engage
    bench --site "$SITE" clear-cache
    bench --site "$SITE" clear-website-cache

Verify catalog sync with python release/sync_provider_catalog.py --check, run offline tests, confirm dropdowns on a test bench, and ensure existing saved connections remain visible. Record v15/v16 and browser acceptance separately. No new provider credentials, requests or telephone actions are authorized by this change.
