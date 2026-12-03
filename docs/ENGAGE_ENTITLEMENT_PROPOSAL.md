# Engage production entitlement — proposal for owner review

Status: DRAFT, not an approved licensing contract. Current Central Server develop commit 9d0a4e6c and platform licensing-api-v1 specify AI tasks only. Do not use an existing AI licence or successful ping as permission to enable Engage. Do not modify the current v1 endpoint or client compatibility.

## Approval required
- Product owners approve the separate Engage entitlement, billing and call limits.
- Central Server owner approves grant issuance, authenticated renewal, revocation, signing-key custody and rotation. No private signing key on client sites.
- Site owner accepts provider charges, caller-consent process, privacy policy, artifact encryption, backup retention, and carrier terminal-state reconciliation.
- Both application and server maintainers approve an integration contract and run cross-repository acceptance before deployment.

## Proposed signed grant
Existing client verifier expects Ed25519 over canonical sorted compact ASCII JSON: product, exact site, route_digest, not_before, expires, directions, max_daily_calls, max_seconds, artifacts. The grant lifetime is at most 24 hours in the existing verifier; shorter expiry and online revocation requirements must be approved before production. No grant issuer or trust anchor is included in Engage. The new pure approval_digest helper binds the exact site, verified provider route fingerprint, saved revision and validated complete settings, including inbound/outbound number mode, allow/block lists, duration, budget and retention. The provider fingerprint still needs binding to current credential revisions and consent voice before activation.

## Required operational gates
1. Validate central signed entitlement and current authorized route on every new call and media admission; fail closed when unavailable, expired, revoked or changed. Do not interrupt carrier terminal reconciliation when route is disabled.
2. Require separate local operator activation; durable stop switch denies new work. Define bounded active-call termination and terminal reconciliation.
3. Preserve exact signature verification, peer identity, reservation idempotency, budget and two-stage consent. Verify actual provider signature and callback lifecycle with an explicitly authorized caller before business use.
4. Require positive current-version service health, private key, encrypted storage, approved backup/retention policy and complete automated and browser acceptance. No automatic calls on install.
5. Define separately the central subscription and usage accounting contract. Current local count is not central billing reconciliation.

## Acceptance matrix
Reject invalid signature, wrong site, wrong route or revision, changed number policies, expired grant, revoked or suspended subscription, excess limits, missing trust anchor, stopped site, replay or duplicate request, unverified carrier, incomplete consent. Verify valid signed grant and consent path with synthetic data first. Real provider call and charges require explicit operator authorization. Do not enable the production route until these checks are accepted.

This document is for review only. No new network endpoint, central server change, token issuance, public activation or provider call accompanies it.
