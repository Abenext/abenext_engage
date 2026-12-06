# Remaining production handover requirements

Review branch only; no new deployment or telephone testing mode. CI 135 passed for the preceding review commit.

## Playback and conversational handover

A completed Gemini generation is not evidence that the caller heard the announcement. Twilio returns a matching mark after buffered media finishes, but clear also returns pending marks. Track the exact stream, announcement generation, pending marker, interruption and timeout; do not treat a cleared mark as playback completion. The offline helper models this distinction only. Actual bridge integration must separately account for carrier disconnects, interruption and media errors. Source: https://www.twilio.com/docs/voice/media-streams/websocket-messages .

Use the short Urdu transfer announcement selected by the reason. AI disclosure is concise and accurate. Existing keypad consent and recording controls remain unchanged until a reviewed replacement is approved. A participant's artifact permissions and data-retention choices must follow the call into any handover. A transfer request is not evidence of consent to recording or sharing a transcript.

## Routing and fallback

Configure verified, administrator-controlled destinations independently of caller speech or model text. Mobile/landline do not require 3CX. A PBX reference requires separately verified provider mapping. Do not derive addresses from caller instructions. Sequential tries priority order; round robin requires a durable, per-agent cursor; simultaneous requires an approved leg budget for all destinations. The offline planner uses row indices and a bounded budget, not dial addresses. Twilio Dial documentation describes a five-second timeout buffer: https://www.twilio.com/docs/voice/twiml/dial . Production must account for carrier-specific timing and the remaining parent call lifetime.

Hold music requires an approved media asset and supported carrier bridge; do not promise hold music from ordinary ringback. Confirm genuine representative acceptance instead of treating ringing, voicemail, or connection alone as human acceptance. Reconcile authenticated parent and child status. On busy/no-answer, attempt next approved destination only if the budget allows and the earlier leg is conclusively ended. On uncertain outcome, stop automatic retries. On all destinations exhausted, offer a callback and save an authorized request only on acceptance. Resume AI audio only after proven bridge release and fresh authorization.

## History and summary

Store transfer reason, masked destination label, provider-confirmed status, attempt count, time and terminal outcome under existing access, encryption, expiry and deletion rules. An unverified event must not appear as a successful transfer. Human handover summary is a minimal authorized draft, not a promise to send the transcript. Callback requests require the participant's affirmative choice and a permitted contact route. The review helper previews status-only events; it does not persist real data or expose a transcript.

## Release blockers

The existing production route admission requires central signed entitlement and exact owner acceptance. Transfer is a new cost-bearing carrier capability; the owner/maintainer-approved contract must bind the transfer configuration, destination mappings, parent/child leg budgets and consent policy. Central installation remains deferred at the owner's request. Do not relax the existing checks. Existing media exit currently hangs up, and its one-use ticket cannot simply be reused to resume after a failed handover; runtime changes require an approved state and reconciliation design. No public endpoints, dial actions, hold music or real callback writes are added in this commit.

Offline helpers cover playback-mark cancellation, estimated priority/round-robin/parallel plans, busy/no-answer, confirmed-human and callback-review transitions. Production integration, audio asset playback, actual handover summary/history and real provider acceptance remain outstanding. Main and installed v0.1.112 remain unchanged.

## Development follow-up (CI #139 passed)
Added an internal 8 kHz mono PCM16 WAV digest validation and PCMU framing function, bounded injected-socket playback with exact final mark, cancellation and stop monitoring, and status-only handover draft with explicit summary-scope validation. These can be used for approved announcement or hold assets under exclusive authenticated stream ownership. Tests exercise synthetic sockets and WAV bytes. No real audio asset is installed, no live stream uses this helper yet, and the previous approved disclosure/keypad flow is untouched. Summary drafts are not delivered to representatives. The live relay must still implement exclusive playback ownership, verified destination mapping/child-call reconciliation, a bounded carrier handover bridge and fresh authorized resume. No carrier write, public route, or Central contract change. CI pending.

## Consolidated coordination batch (CI #141 passed)
Added a single bounded internal coordinator connecting announcement acknowledgment, hold ownership, approved destination-index groups, durable observation ordering, failure handling, and release-before-resume through an explicit injected adapter contract. Regression coverage exercises sequential, round-robin, simultaneous, no-answer/busy, uncertain result, stop, missing acknowledgment and failed release using synthetic adapters. The coordinator has no production adapter, provider connections, route registration or entitlement issuer. It does not attest carrier observations itself. A real adapter must independently enforce verified mapped destination ownership, parent/child budgets and reconciliation, valid transfer-specific signed entitlement, media ownership, stop/consent controls and fresh resume admission. Hold assets and Urdu announcement files are not provisioned. Actual provider acceptance and browser/installation evidence remain outstanding. No main, Central or installed-site changes. CI pending.

## Cross-component integration verification (CI #143 passed)
Added tests joining the actual encrypted SQLite history, audio frame conversion and acknowledged playback, coordinator, and bounded handover summary policy in one fixture. Carrier responses, audio bytes and authorization are synthetic; tests do not contact providers, grant entitlements or certify that a person heard audio. Coordinator now monitors stop state during asynchronous operations and cancels the local await on stop; cancellation does not prove carrier termination. Uncertain attempts retain their pre-dispatch record for reconciliation. Existing parent-call adapter has no child-leg or conference ownership implementation and current one-use media claim cannot be reused. Remaining actual provider adapter, approved Urdu/hold assets, verified child-leg reconciliation and fresh authorized resume, plus provider/site acceptance are explicit release blockers, not complete features. CI pending. Central contract, main, and installed application unchanged.

## Production service / existing consent acceptance (CI #145 passed)
Added in-process ASGI acceptance tests of the existing service with genuine Twilio SDK signature verification using fictional credentials, separate AI and artifact consent stages, decline and empty input, incorrect path signatures, early/replayed consent, one-use media claim, stopped/unauthorized admission and missing Urdu voice rejection. No real phone call, provider session or approved grant is involved. Existing keypad consent is tested as implemented, not accepted as the requested future verbal consent UX. The installed production service remains locked. These checks do not mark site acceptance flags as complete, do not activate the service, and do not replace actual caller/provider evidence or the approved signed entitlement. CI pending.

## Shared contract compatibility vector
Both review repositories contain the identical public synthetic Ed25519 vector for example.invalid, a fictional site and fixed historic test time. The private test key was discarded. Central tests compare its actual grant builder and canonical bytes to the vector; Engage tests consume it through its actual response validator and reject changed site, digest, expiry, limits and tampering. This is offline interoperability evidence only, not a real site grant, signing key provisioning, endpoint acceptance, permission to activate, or actual provider verification. No production configuration or existing AI licensing change. CI results pending.


## Follow-up: review-only consent wording and pre-dispatch checks

The coordinator rechecks authorization and remaining parent time after durable
ringing reservation, before any child-leg adapter invocation. Revocation or
insufficient time leaves the reservation uncertain for reconciliation; no retry
or AI resume. Playback rechecks stop at the success boundary. Synthetic
regression tests cover these paths. This does not add a carrier adapter or
establish production media ownership.

Draft natural Urdu consent wording for owner/voice review only (not deployed):

- AI disclosure: السلام علیکم۔ میں ایک خودکار اے آئی معاون ہوں۔ آپ سے بات کرنے کے لیے آپ کی آواز اے آئی سروس کے ذریعے استعمال ہوگی۔ کیا آپ اس پر رضامند ہیں؟
- Artifact disclosure (include only requested uses and actual retention):
  اس کال کی [ریکارڈنگ / گفتگو کی تحریر / اے آئی خلاصہ] زیادہ سے زیادہ [مدت] دن تک محفوظ رکھا جائے گا۔ کیا آپ اس کی الگ سے اجازت دیتے ہیں؟
- Decline: ٹھیک ہے، آپ کی اجازت کے بغیر یہ عمل نہیں کیا جائے گا۔

Existing keypad consent remains unchanged. Do not use a generated or recorded
asset until its exact content, voice, language, digest and delivery are approved;
do not interpret silence, interruption, mere playback completion or a transfer
request as affirmative consent. Actual speech consent recognition and playback
integration, authenticated child-leg adapter, hold ownership, confirmed human
handover, fresh resume, callback persistence and real provider acceptance remain
open. Main, Central licensing and installed sites are unchanged.


## Callback review evidence persistence

The existing encrypted transfer history now supports a completed callback
offer followed by a distinct accepted or declined observation. A dedicated
internal interface binds evidence to the original parent SID, route digest,
peer hash and outgoing number policy, requires active consented media and
rejects new choices after stop, expiration or media closure. Replays are
idempotent; conflicting or out-of-order observations are denied. The
original peer number is not added to the history. Existing retention and
administrator status access apply. This is a manual review status, not a
callback queue, scheduled call, verified speech detector or authorization to
dial. Actual authenticated offer/choice recognition, fresh media resume,
contact resolution, callback scheduling and carrier handover remain pending.
No new public endpoints, provider requests, license changes or deployment.


## Combined routing, audio, Urdu consent and callback scheduling increment

- Internal Twilio Dial TwiML plan accepts mobile/landline and separately
  mapped TLS SIP/3CX/PBX references; mapping digest, group/leg limit,
  remaining-time buffer, no recording, exact fixed callback paths. Those
  callback paths are NOT registered. No carrier request or actual bridge.
- Pure reconciliation requires independently verified exact child account,
  parent, destination and direction, all expected child identities, separate
  representative affirmative acceptance and confirmed bridge. Unknown or
  answered-only state stays uncertain. Fresh-resume gate requires prior
  terminal failure, release, stopped hold, caller present and fresh authority.
- Urdu audio preparation binds the exact stage, requested artifact uses,
  retention text and WAV digest. Hold asset uses bounded PCM validation.
  No audio recording generated or hosted, no provider speech consent
  recognition, existing live keypad path remains unchanged.
- Exact UTC due time can be captured with a callback offer and becomes a
  scheduled manual-review request only on separate affirmative acceptance.
  Due reviews are exposed internally only after parent terminal evidence and
  media closure. Encrypted payload and retention reused, no new table,
  no scheduled call or automatic provider dispatch.

Twilio references: https://www.twilio.com/docs/voice/twiml/dial ,
https://www.twilio.com/docs/voice/twiml/sip ,
https://www.twilio.com/docs/voice/twiml/gather .
Synthetic regression tests added; current CI and real-provider acceptance
pending. A production adapter must still implement authenticated screen and
result callbacks, durable child-leg dispatch and mapping verification,
exclusive bridge/hold ownership and fresh media session, approved Urdu audio
and actual participant acceptance, callback contact resolution/revocation and
authorized dispatcher. Main, Central and installed sites unchanged.


## Signed representative screening and one-use delivery claim

An internal transfer-screen service claims exact mapped TwiML once against
the existing encrypted ringing reservation. Child screen and choice handlers
validate actual Twilio SDK-compatible signatures for separate fixed paths,
read the exact child through an injected authenticated carrier reader, bind
the parent/account/direction/destination and require a preceding screen.
An explicit keypad acceptance reserves one representative; replay, decline,
stop and stale mapping fail closed. The carrier adapter now supports a
fixed-origin read for an independently authorized child context. No provider
write is added. The encrypted screening record has a short expiry; cleanup
must run with the existing retention task. Acceptance alone is not bridge
confirmation and does not update history to human_confirmed.

The new internal handlers are not registered publicly. Parent stream
quiescence and actual redirect/bridge dispatch, result/child terminal
reconciliation, approved assets, fresh media resume, callback dialing and
live acceptance still require implementation/verification. References:
https://www.twilio.com/docs/voice/twiml/number ,
https://www.twilio.com/docs/voice/twiml/sip ,
https://www.twilio.com/docs/voice/twiml/gather .
Synthetic signed fixtures only; no site, main or Central change.


## Guarded carrier, audio and callback dispatch integration

- Added internal fixed-origin parent call REST redirect after authenticated
  active-parent read, independently approved bridge/handler readiness,
  exact durable one-use TwiML claim and fresh admission. No default context
  loader, public route or live redirect. REST submission is not human
  connection evidence. Twilio call modification reference:
  https://www.twilio.com/docs/voice/api/call-resource .
- Added exclusive-stream approved hold playback, Urdu disclosure followed
  by separate DTMF choice and a fresh-session resume gate. No voice asset
  provisioned, no natural speech consent, no reuse of old media ticket.
- Added internal due callback dispatcher with fresh permission/route/peer
  binding, 15-minute review window, durable single claim and existing
  outgoing CallFlow; no scheduler hook or provider call executed.
- Existing retention cleanup removes expired encrypted screen payloads
  while retaining the claim tombstone until transfer history expiry.
- Added synthetic audio and dispatch tests. CI pending.

Still not production-ready: existing WebSocket finalizer closes media and
marks the parent uncertain; a provider-verified ownership transition,
signed endpoint registration and actual bridge/result reconciliation are
required before enabling redirect. Approved audio, fresh AI media admission,
callback scheduler registration and actual authorized end-to-end calls
remain open. No main, Central, installed-site or licensing change.


## Opt-in signed child status and Dial result endpoints

Added a TransferCallbacks service and optional registration on create_app.
No production startup injection is configured. The service verifies exact
Twilio SDK-compatible signatures, parent/account and independent child
reads, persists encrypted child identity/status, rejects conflicting
terminal evidence, and checks signed DialBridged with the separately
accepted representative and all expected terminal child legs. Missing or
inconsistent evidence remains uncertain. No result callback can assert
human handover from answer alone. The conservative result returns Hangup,
not a fabricated fresh media ticket or a new dial. This differs from the
desired final fallback and must be replaced by an accepted ownership
transition before enabling the feature. ASGI synthetic signed regression
tests added. Twilio references:
https://www.twilio.com/docs/voice/twiml/dial
https://www.twilio.com/docs/voice/twiml/number
Production media ownership transition, resume ticket, actual hold audio
provision, scheduler and provider acceptance remain pending. Main,
licensing and deployed sites unchanged.


## Fresh ticket and optional scheduler increment

Fixed the prior CI regression (missing httpx) by using the repository's
existing raw ASGI testing pattern; no extra production dependency.
Added a durable single fresh-ticket rotation after independently confirmed
failed transfer, exclusive old socket release, hold clear, current
authorization and remaining time. Restricted to non-retaining calls;
artifact segmentation and actual media handoff/finalizer wiring are not
implemented. A new relay must independently enforce the original deadline.
Added private owner-only WAV asset loading with exact hash, no symlinks,
format limits. No actual approved Urdu/hold WAV has been supplied.
Added one-job-per-tick optional callback scheduler integrated with the
ASGI lifespan only when explicitly injected. No production resolver,
scheduler instance or live activation exists. Existing admission and
durable dispatch checks remain. Added synthetic regressions for ticket
rotation, private assets and scheduler gating; CI pending. No provider
call or deployment performed. Main and licensing unchanged.


## Consolidated opt-in handoff runtime

The ASGI relay can accept explicit caller DTMF 9 only when a separately
injected runtime is present and retention features are off. It closes
the AI connection and relay tasks before exclusive carrier playback,
plays approved announcement and hold assets, reserves one child, submits
the guarded REST redirect, and waits for the matched provider stream
stop before skipping the old media finalizer. Signed failed Dial results
can invoke the runtime fresh-ticket path after separate parent/release
checks. Rotated tickets use their original remaining relay deadline,
not a full new time allowance. Current limitation: single-leg transfer,
no recording/transcript during handoff, one resume, explicit keypad
trigger, pre-ring hold clip (not continuous ringing hold). Requires
independently approved context, asset and parent-evidence loaders and
opt-in registration. No implicit production activation or license change.
The original media stream must not be closed before call redirection;
see https://www.twilio.com/docs/voice/twiml/stream and
https://www.twilio.com/docs/voice/media-streams/websocket-messages .
Live test evidence, verified mappings, production loader/entitlement,
actual approved audio and scheduler contact-permission resolver remain
unavailable in this development session. Synthetic tests added.


## Consolidated production composition and acceptance boundary

Production accepts an optional independently authorized transfer-admission
implementation and composes runtime, signed callbacks, carrier reads and
callback scheduler. Default serve() supplies none. The in-process owner
resolves signed callback context; release is acknowledged after socket
close. Result callbacks clean up the owner and finalize non-retaining old
media when no fresh ticket is issued. Callback peer resolution verifies
the original carrier call and current number policy plus independent
contact permission. Expired callback windows do not block subsequent
jobs; administrator history displays scheduled review and dispatch claim.
An original eight-second hold draft generator is available:
python release/generate_hold_draft.py /path/to/new/hold-draft.wav
Listen and approve exact SHA before private provisioning. No automatic
approval, third-party music or live generation.

Still required: production admission implementation and approved grant,
speech-based triggers and natural Urdu consent, approved Urdu and hold
assets, continuous hold during ringing, actual callback offer integration,
multi-leg/recording transfer scenarios, real-provider and Frappe install
acceptance. The optional runtime currently supports one explicit DTMF-9
single-leg transfer for non-retaining calls. Never substitute permissive
loaders. No deployment, licensing change or actual carrier write occurred.


## Consolidated callback offer and simultaneous group update

The opt-in runtime now reserves an actual approved group of up to ten
simultaneous child destinations, with the existing exact mapping and
signed result reconciliation. Sequential/round-robin still selects only
one group for a handoff; no automatic second redirect is permitted.
The resumed authenticated media path can play an approved callback
appointment prompt before opening AI, then accept an explicit keypad
choice. The original active caller is independently read from the
carrier, not supplied by a browser or model. The exact UTC appointment,
language and audio are digest-bound; stop, stale approval, silence or
unconfirmed playback cannot schedule a callback. Production composition
accepts this only through an independently authorized callback_offer
loader and continues to require separate current permission at dispatch.
Synthetic regressions added; actual provider acceptance and audio approval
are not established. Natural speech consent, speech-based transfer
triggers, continuous custom ringing hold, sequential retry and
recording-enabled handoff remain incomplete. No deployment or licensing
change.


## Explicit spoken transfer trigger

Optional production admission can separately approve transient input
transcription for a non-retaining transfer-enabled call. Whole-utterance
Urdu/English/Roman Urdu phrases request a human transfer; partial,
negative, interrupted, oversized, or model-output text does not.
No stored transcript is created by this trigger. The existing DTMF-9
path remains. This is a limited explicit request recognizer, not a
general AI intent classifier or a consent mechanism. No provider
accuracy or natural-speech consent acceptance is claimed.


## Bounded sequential retry and standard ringback

The signed Dial action can now return the next separately reserved,
one-use Dial document after verified busy/no-answer/failed, if the
original independently approved context explicitly permits
sequential_retry. Retry stays within the original mapping, ordered
destination and remaining lifetime/leg budget. Conflicting/replayed
result events cannot trigger another continuation; unknown outcomes
do not retry. The Dial document requests answerOnBridge and normal
carrier ringback; this is not custom continuous hold music. No
additional REST redirect is issued for the subsequent group. Live
provider validation remains required. See Twilio Dial and Number
documentation. No production enablement or entitlement change.


## Optional carrier-side Urdu verbal consent

An explicitly approved Urdu route may opt into carrier Gather speech
recognition using ur-PK and googlev2_chirp_3, subject to actual account
compatibility and independent authorization. The complete disclosure
is emitted before opening Gather; it explains speech recognition, the
AI provider and separate artifact use where applicable. Each consent
stage accepts only its exact affirmative Urdu sentence with finite
confidence >=0.90, or an unambiguous keypad 1. No result, missing/low
confidence, negative text, wrong stage or conflicting input declines.
No speech text is persisted by this path. Carrier-side recognition is
not guaranteed and the production broker does not issue this flag.
No provider requests or live consent tests have been performed.
References:
https://www.twilio.com/docs/voice/twiml/gather
https://docs.cloud.google.com/speech-to-text/docs/speech-to-text-supported-languages


## Recording-enabled AI-segment handover and UAT

The opt-in runtime can now park the separately consented AI audio and
transcript in encrypted private storage, preserve the original retention
deadline, and combine the pre-transfer and resumed AI segments when the
parent finishes. A separate admission decision and context flag are
required. Human/hold/screening audio is intentionally not recorded by
this AI artifact mechanism; recordings must not be presented as full
call recordings. An artifact-enabled resume requires the durable parked
segment, original route and stage-2 consent. Regression covers encrypted
park, duplicate denial, one-use fresh ticket, merge and cleanup. No
provider call has been performed. See UAT_RUNBOOK.md for remaining gates.


## Bounded caller-confirmed escalation

An optional independently approved escalation bundle binds the language,
exact confirmation prompt, WAV digest, selected reasons and repeat count.
Transient complete AI output utterances can suggest complex_query,
no_answer or repeated unrecognized. Model output alone cannot authorize
a transfer. The existing relay and AI socket shut down before exclusive
confirmation playback. Only a post-playback keypad 1 authorizes a
handoff; keypad 2 or timeout continues the original call within its
remaining budget, with no second advisory offer. Stop or uncertain
playback ends the path. Reason is preserved in transfer history and
sequential retry, and requires the approved reason-specific announcement.
The transient classifier is deliberately limited to exact phrases, not
general semantic or provider-validated intent detection. The default
production entrypoint still has no independently approved transfer
admission. Continuous custom hold, approved assets, real-provider and
site UAT remain blocked. No licensing or deployment change.

Read-only release/uat_preflight.py helps identify local installation
metadata and explicitly reports remaining acceptance as unverified.


## Exact announcement/hold bundle review

Added a private WAV bundle verifier, with optional production composition
through the independently authorized admission adapter. Site, route,
mapping, configured trigger set, language, exact announcement scripts,
filenames and audio hashes are bound to the owner-reviewed manifest digest.
No voice file or manifest is auto-approved. A generated original eight-second
hold draft remains a candidate asset. Existing Dial uses normal carrier
ringback. Continuous custom hold while dialing requires an alternative
Conference/Queue runtime with verified participant ownership, wait/hold
media, screening, cancellation, reconciliation and authorized budget.
It is not implemented by this audio bundle. No provider call or deployment.
Provider references:
https://www.twilio.com/docs/voice/twiml/dial
https://www.twilio.com/docs/voice/twiml/conference
https://www.twilio.com/docs/voice/api/conference-participant-resource


## Reviewed preferred hold sample

The user accepted the sound of the separately supplied 15-second soft
piano WAV. A local provisioning command binds its exact SHA256 and
format, creates the protected versioned file without overwriting a
different file, and emits the hold manifest entry. This does not approve
the complete site/route bundle, create an entitlement, change a live
configuration, or enable continuous ringing music. The WAV is supplied
separately. See UAT_RUNBOOK.md.
