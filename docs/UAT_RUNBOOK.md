# Abenext Engage — UAT and release runbook

Scope: review branch intelligent-transfer-review, target abenext.com first.
Do not test real customers, disclose credentials, force-push main, bypass
the signed grant, or mark synthetic fixtures as live evidence. Licensing
and final customer release remain deferred. UAT is an explicit acceptance
activity, not a claim that this branch is production-ready.

## Gate 1 — review candidate and prepare isolated environment

- Record exact commit, CI run URLs and conclusions. Require green CI on
  the exact candidate; review diffs before installation. Current branch
  contains optional runtime paths that default production serve() does
  not activate.
- Use an approved isolated Frappe test site and test-only accounts,
  approved provider/test numbers and budget. Back up database, files,
  configuration, and original private artifact key. Verify restore plan.
- Run existing offline checks in the private runtime, from app root:
  `python -m unittest discover -s tests -v`, and the JS syntax checks
  from CI. Existing `release/verify_live_install.py` performs an explicit
  private-key initialization as part of verification; do not run it
  against an unapproved site or use it to overwrite a key.
- Record installation/package version and screenshots. Verify private
  socket, permissions, loopback service, HTTPS ingress, CSRF, guest
  denial, non-admin denial, tenant isolation and stop switch. Do not
  treat a health response as carrier acceptance.

## Gate 2 — GUI and saved configuration

- Open every Engage workspace/page; inspect desktop/mobile layout,
  left navigation, QuickBooks-style setup, headings, forms, checkboxes,
  list filters, loading/error/empty states, and browser console.
- Configure each offered provider using test credentials. Check masked
  secrets, save/reload, invalid-key behavior, voice selection, Verify
  Agent Voice, stop playback and replay existing audio without a new
  charge. Verify settings do not bleed across sites/agents.
- Configure Twilio/Gemini live route and every transfer destination:
  mobile, landline, verified TLS SIP/3CX mapping, queue/PBX mapping.
  Validate E.164, invalid references, duplicates, self-route and limits.
- Confirm all runtime inputs are independently approved and bound to
  the original route, and approved Urdu/English consent, announcement,
  callback and hold WAVs have exact digests. Review the hold draft
  generator; do not assume a generated tone or default ringback is
  approved custom continuous music.

## Gate 3 — live carrier UAT (blocked until authorized)

- Verify separate AI/audio and artifact consent. Test keypad and Urdu
  speech, both stages, missing/low confidence, silence and negative or
  contradictory input. Validate real carrier recognition compatibility.
- Run incoming/outgoing test calls, stop button/DTMF 0, invalid signature,
  changed grant, changed configuration, limits and duplicate request.
- Test explicit Urdu/English/Roman Urdu transfer requests and keypad 9.
  Test model output, incomplete and negative speech. Also test opt-in complex query, no answer and repeated misunderstanding
  advisory detection: no automatic dial, exact approved confirmation prompt,
  keypad 1 transfers, keypad 2 or silence resumes AI within the original
  deadline, zero stops. Whole-utterance matching is limited; general
  semantic classification and provider accuracy remain unverified.
- Test sequential/round robin/simultaneous routing with approved test
  destinations; successful representative acceptance and independently
  verified bridge, rejected screen, voicemail, busy/no-answer/failed,
  all busy, missing sibling and late/replayed signed events. Confirm
  no duplicate attempt, no reroute when uncertain, and deadline holds.
- Confirm approved announcement, pre-ring hold clip and normal ringback.
  Continuous custom ringing hold is still not implemented: mark blocked
  rather than passed. Actual continuous custom hold requires an accepted
  carrier/conference design and separate tests.
- Failed transfer: confirm new AI media ticket, old ticket denial,
  original time limit, no parallel AI audio, explicit callback offer
  and exact appointment; consent 1, decline 2, silence, stop, expired
  appointment. Verify scheduler dispatch once, current contact policy,
  opt-out, restart/crash, no duplicate charges. Production admission
  implementation and signed authorization are prerequisites.
- Recording mode: verify separate consent, encrypted pre-transfer AI
  segment, fresh AI segment after failure, artifact expiry, privacy
  boundaries, no recording of human leg, no summary implying full
  recording. Confirm this limitation with owner; full human-leg
  recording requires separate design and participant consent.

## Gate 4 — sign-off and controlled release

Record each case with ID, tester, exact version, result, evidence and
defect. Do not attach phone numbers, raw credentials, transcripts or
private audio to public issue comments. Require all critical cases pass,
no unresolved critical/high defects and explicit owner approval. Any
blocked feature remains disabled; no unverified claims. Merge and install
only after review and accepted UAT plan; never use main as an experiment.
Confirm rollback on the isolated site before touching customer sites.

Licensing: Central contract and customer activation at the end, using
the approved authority. Real production startup depends on the existing
grant gate; no local bypass even for UAT. If a valid test entitlement
is not available, only offline/staging non-call UAT can be performed.


## Read-only UAT preflight

From the app checkout, run:

```bash
python release/uat_preflight.py --bench /home/frappe/frappe-bench --site abenext.com
```

Use the actual approved bench/site if different. This command reports the
checked-out commit, dirty tree, installed site listing, protected runtime
and artifact-key metadata, approved-audio directory metadata and stop
switch status, without loading credentials, opening the private ledger,
creating a key, running a migration, calling a provider or enabling service.
A clean local preflight does not imply signed authorization, audio approval,
live runtime or UAT pass. Run offline tests separately and record results.


## Audio bundle review

The original eight-second hold draft can be generated without provider
requests: `python release/generate_hold_draft.py /path/to/new/hold-draft.wav`.
Listen to the draft and to every recorded announcement. The optional
production admission adapter may supply an exact audio_manifest(ctx,route)
result containing manifest and owner_digest. The manifest contains site,
route_digest, mapping_digest, language and assets. Each asset contains a
simple WAV filename and SHA256; files live in the existing protected
engage-transfer-audio directory. transfer_audio_bundle.scripts lists the
required announcement texts for the configured trigger set. review()
validates content and returns an exact manifest digest for independent
owner review; computing a digest is not approval. approved_assets()
requires the independently approved digest. Changed site/route/mapping,
missing/extra assets, changed audio, or changed language deny admission.
This mechanism covers announcements and the pre-ring hold clip, not the
separate initial consent or appointment-specific callback audio.


## Preferred soft-piano hold asset — user listening review

The 15-second soft-piano sample was accepted for sound quality. Use the
exact supplied Abenext_Hold_Music_Soft_Piano.wav, not the older tone draft.
SHA256: 070e2a36e66d2aff9f966f3dd9e898e3d77fdf2e863e834a87f7526204964c22.
The binary is supplied separately, not bundled in the review branch.
After reviewed installation and copying the WAV to an operator-owned
location, run as the site owner from the app checkout:

```bash
python release/provision_preferred_hold.py --private /home/frappe/frappe-bench/sites/abenext.com/private --source /path/to/Abenext_Hold_Music_Soft_Piano.wav
```

The command checks the exact sample, installs a versioned private WAV
without overwriting any existing different file, and prints the hold
manifest entry. Sound-quality acceptance is not approval of the complete
route-specific audio bundle or live call entitlement. Include the entry
in the independently reviewed manifest. Do not execute against customer
sites or activate services as part of this step. Actual continuous
ringing hold and carrier tests remain blocked.


## Continuous hold and Urdu recording review

The offline conference_hold_review module now illustrates a two-person
moderated conference with the caller waiting, approved piano asset loop,
and screened representative starting the conference. The wait document
uses a same-origin Play and Redirect loop. None of its endpoints are
registered, and no REST participant creation or live bridge is enabled.
The live Dial path remains unchanged. Before delivery to a carrier,
implement and independently test durable room and participant claims,
signed callback admission, exact conference SID reconciliation, the
approved static asset endpoint, one winner, deadline-driven hangup,
failure cleanup and fresh media resume. This is not a live implementation.
Reference: https://www.twilio.com/docs/voice/twiml/conference

See URDU_AUDIO_RECORDING.md for actual voice recording scripts and
review requirements. The locally accepted piano WAV is checked by
uat_preflight.py after safe provisioning. The metadata preflight does
not verify full bundle approval or production authorization. Default
serve() still does not activate a production transfer admission
implementation or callback scheduler. No live installation, paid call,
or licensing change was performed.


## Terminal media recovery regression

The media maintenance loop now attempts bounded local recovery of an
orphaned claimed media reservation only after existing authenticated
terminal call evidence and the original consent lifetime plus a
120-second grace period. It preserves already parked, consented AI
segments within their original retention deadline; incomplete recordings
are explicitly labeled. It does not infer success, create a new recording,
dispatch another call, or release any active or uncertain carrier call.
Reopening the same ledger is idempotent. UAT: terminate the original call
after an interrupted transfer/failed resume, verify the reservation
remains closed only after terminal evidence and grace, verify any parked
audio and expiry, then verify the next authorized call is no longer
blocked by stale media ownership. Actual carrier UAT remains pending.
