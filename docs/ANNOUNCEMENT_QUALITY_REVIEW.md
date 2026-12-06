# Announcement audio quality review

Generate a review WAV from an explicitly authorized isolated speech provider, or upload a licensed Manual WAV. The resulting file is saved privately for the exact agent, role and draft revision. Use Preview Saved WAV to listen, verify wording, language, quality and rights, then explicitly record quality approval. The protected receipt binds the exact script, locale, provider, voice, revision and WAV SHA-256. A changed revision or changed audio invalidates the receipt; preview reads the current status. This receipt is not a route-bound manifest approval, caller consent, entitlement, or live activation. All live gates remain unchanged.

Review recordings and receipts are per-agent/role slots, not publicly served. Current slots can be deleted from the UI; stale invalidated slots remain inaccessible pending operator cleanup. No automatic deletion of existing recordings was authorized.

Run the complete offline UAT suite in an isolated worktree, including test_announcement_review_receipt.py and other announcement tests. Then verify browser controls and dedicated provider requests on an isolated site. No production pull until the release checks are confirmed.
