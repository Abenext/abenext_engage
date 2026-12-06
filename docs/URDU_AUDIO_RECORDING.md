# Urdu voice recording — UAT script sheet

Record with a natural Urdu speaker or approved Urdu TTS voice. These are
recording scripts, not audio files. Use mono PCM16 WAV, 8000 Hz, maximum
20 seconds for each asset. Listen to each file, verify exact text and
comfortable speed, and independently approve the final hashes. No
automatic speech-generation request or provider charge is authorized here.

## Announcement files (Urdu)

- announcement.wav — جی ضرور، میں آپ کی کال اپنے نمائندے کو منتقل کر رہا ہوں۔
- announcement_unrecognized.wav — معذرت، میں آپ کی بات ٹھیک سے سمجھ نہیں سکا۔ میں آپ کی کال اپنے نمائندے کو منتقل کر رہا ہوں۔
- announcement_no_answer.wav — جی، اس معاملے میں ہمارا نمائندہ آپ کی بہتر رہنمائی کر سکے گا۔ میں آپ کی کال منتقل کر رہا ہوں۔
- announcement_complex_query.wav — اس معاملے میں ہمارا نمائندہ آپ کی بہتر مدد کر سکے گا۔ میں آپ کی کال منتقل کر رہا ہوں۔

## Escalation offer

کیا آپ کسی انسانی نمائندے سے بات کرنا چاہتے ہیں؟ منتقلی کے لیے ایک دبائیں، گفتگو جاری رکھنے کے لیے دو دبائیں، یا کال ختم کرنے کے لیے صفر دبائیں۔

Use the exact transfer_escalation.PROMPTS entry for the selected language.
Bind this separate recording to the escalation approval digest.

## Initial consent and artifact consent

Use the exact disclosure generated from the active settings by
transfer_consent_assets.urdu_text(settings, stage) for the reviewed
audio-asset design. The existing live CallFlow uses its own carrier Say
and Gather disclosure; this recording sheet is not a replacement for
that signed consent flow. Stage 2 must mention the actual selected
artifact types and retention days. The carrier speech-recognition
option has its own additional disclosure and precise affirmative phrase.
Do not record a generic approval for every configuration.

## Callback offer

Generate the exact language and UTC appointment from
transfer_callback_offer.offer_text(due_at, language). A static generic
callback recording cannot be reused for a different appointment.

## Hold music

Use the user-reviewed 15-second soft-piano WAV with SHA256
070e2a36e66d2aff9f966f3dd9e898e3d77fdf2e863e834a87f7526204964c22.
Provision with release/provision_preferred_hold.py; the entire route
audio manifest still needs independent approval. Do not use the old
tone generator as the default. Continuous conference hold remains
review-only until live integration passes UAT.
