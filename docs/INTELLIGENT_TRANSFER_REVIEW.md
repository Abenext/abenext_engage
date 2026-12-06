# Intelligent transfer — proposed scope extension

Status: configuration-policy foundation for review; not production routing or a release. Based on v0.1.112. Central licensing remains unchanged and is not deployed.

## Owner-requested behaviour
- Incoming and outgoing share a natural Urdu conversation flow. Do not repeat AI identity unnecessarily; provide an accurate initial automated-assistant disclosure. Explore accessible verbal consent instead of keypad entry, subject to applicable consent and approved media design. Recording, transcript and summary remain disabled until their required authorization is established. Existing two-stage consent controls are unchanged.
- Transfer when a caller asks for a person, the assistant cannot answer reliably, two clarification attempts fail (configurable 1–3), or the issue requires human assistance.
- Before any transfer, finish the spoken announcement: “Ji, is silsile mein hamara representative aapki behtar rehnumai kar sakega. Main aapki call transfer kar raha hoon.”
- Multiple mobile/landline destinations may be used without 3CX. Optional 3CX/SIP/PBX/queue destinations use administrator-approved route references. Sequential, round-robin and simultaneous strategies are requested.
- Pending implementation: authenticated provider route mappings, bounded hold and fallback, actual transfer status, media interruption and ownership handover, safe resume if no human answers, authorized callback request and minimal handover summary. Never imply a transfer succeeded until carrier evidence confirms it.

## Provider constraints
Twilio documents mixed Number/Sip/Client parallel dialing (up to ten destinations), Dial timeout and action callbacks: https://www.twilio.com/docs/voice/twiml/dial and https://www.twilio.com/docs/voice/twiml/sip .
3CX routing depends on configured trunk, DID and destination mapping: https://www.3cx.com/docs/manual/sip-trunks/ .
A bare extension does not establish an accessible provider route.

## Acceptance before implementation of runtime
Review scope with platform/central maintainers; preserve existing grant and owner checks. Bind the approved transfer route set, provider credentials revision, cost and call-leg budget to the authorized configuration. Require verified destination control, prevent loops and duplicate dispatch, and respect the stop control and consent restrictions on both legs. Confirm playback completion before routing, authenticate callbacks and reconcile the parent and child calls. Define bounded timeout and voicemail/no-answer handling. Verify no recording or transcript without required consent, and no unauthorized summary sharing. Actual carrier calls require explicit operator authorization and provider verification. No new telephone testing mode.

## This branch
Pure local transfer draft validation and offline tests only. No GUI persistence, external network access, provider call, audio upload, routing, change to consent, entitlement or live runtime. Main and installed version are unchanged.

## Review progress
- Encrypted per-agent configuration draft and administrator destination editor added; previous commit CI passed.
- Offline conversation decision/announcement sequencing model and tests added. Two consecutive failed understanding attempts by default; immediate announcement on unanswered query, human request or complex query when configured. Interrupted announcement returns to conversation. Preview unavailable and answered outcomes. These are simulated review events only, never carrier evidence or permission to route. Actual Gemini integration, playback acknowledgment, provider mapping, hold/fallback, callback persistence and live handover remain pending. Main and authorization unchanged.

- Single-owner development approval recorded; deployment not authorized. Added encrypted, retention-limited transfer observation persistence bound to the existing consented parent call and original route, duplicate/order/transition checks, and a status-only column in the existing Administrator live history. Regression fixtures use synthetic calls only. No runtime writer, carrier bridge or new public route is enabled; provider evidence and production acceptance remain required. CI pending.
