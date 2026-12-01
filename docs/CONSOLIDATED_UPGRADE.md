# Consolidated development update v0.1.69

No new pages or DocTypes. Existing Voice Studio offers a reviewed knowledge source and explicit prior-turn context consent; only fictional data may be used. A maximum of two preceding text turns are stored in browser memory, not a continuous streaming connection. The selected source is bounded to a 1200-character excerpt. The microphone time limit and cooldown remain. Provider charges may apply.

Existing Call Review can link terminal isolated Call Log evidence, never a live customer call. Existing Commitments can create an internal follow-up; this is not an external call or notification. The existing queue remains simulation-only.

Existing sites need the cumulative catalog schema reload and the optional Call Review link. During authorized maintenance, back up with files and deploy the committed source. Reload only:

    bench --site "$SITE" reload-doc abx_engage doctype abx_engage_agent
    bench --site "$SITE" reload-doc abx_engage doctype abx_engage_voice_provider
    bench --site "$SITE" reload-doc abx_engage doctype abx_engage_call_review

Build assets, clear site and website caches, reload workers and verify. Do not run bench migrate on a customer site. Confirm the private runtime using the existing runtime_setup CLI during authorized maintenance. No automatic customer upgrade or rollback claim.

On a dedicated isolated E1 test site only, after a terminal reconciled attempt and expiry, the operator may explicitly remove protected raw evidence using:

    bench --site "$SITE" execute abenext_engage.call_artifact_admin.purge_expired --kwargs '{"confirmation":"AUTHORIZE_EXPIRED_E1_ARTIFACT_REMOVAL"}'

Sanitized DB metrics remain. File backups have their own retention obligations. Unknown/uncertain outcomes or missing expiry evidence require manual review.

Production media bridges, SIP/PBX, AI call review automation, paid calling, full-duplex streaming, customer onboarding and licensing acceptance remain locked or pending. Follow the existing 17-point register. No credentials or live calls were used in development.
