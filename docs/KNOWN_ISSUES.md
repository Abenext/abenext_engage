# Installation and configuration issue register

Record sanitized reproduction, root cause, version, regression coverage and actual site verification separately. Never record real credentials, phone numbers, encryption keys, request bodies or customer data.

| ID | Observed symptom | Root cause / fix | Acceptance status |
| --- | --- | --- | --- |
| ENG-001 | Repository access rejected (403) | Repository permission/authentication required; authorized SSH or token; never embed credentials in ZIP. | Environment prerequisite, not app-code fix. |
| ENG-002 | Provider save disabled / storage unavailable | CLI list worked; browser later saved after cache/worker troubleshooting. Exact HTTP cause not captured. | Saved provider confirmed on development site; cold install HTTP acceptance pending. |
| ENG-003 | Setup manual occupies whole popup | Native collapsed disclosure; oversized SVG fixed using shared icon class and fixed 16px sizing v0.1.34. | Full browser layout regression pending. |
| ENG-004 | Internal development labels | v0.1.32 professional headings; truthful locked states retained. | Visible update confirmed; no production activation. |
| ENG-005 | Provider delete fails HTTP 417 | CLI deletion succeeded; guarded row lock and refresh recovery v0.1.37. v0.1.39 adds sanitized exception class. | Backend verified; browser failure root cause still open. Never force delete. |
| ENG-006 | Twilio credentials remain Pending | Confirmed site encryption key absent, zero encrypted DB passwords. Standard Frappe generator repaired development prerequisite; v0.1.38 read-back; v0.1.39 install-time key initialization. | Key generated successfully; development screenshot confirms stored credentials readable. Actual account access remains unconfirmed. |
| ENG-007 | API changes not visible to HTTP workers | CLI and HTTP workers may differ until reload. Cache clear not a process restart. | Coordinate worker reload during maintenance; verify HTTP. No automatic shared bench restart. |
| ENG-008 | CI asset-version assertion mismatch | Update template assertions with release versions. | v0.1.38 CI passed; track next release independently. |
| ENG-009 | Shell diagnostic wrong site path | Use bench --site execute, not manual relative path. | Corrected diagnostic succeeded. |

| ENG-010 | Credential save confirmation not prominent | v0.1.40 visible success/error feedback adjacent to Save Credentials; scroll into view after response; only confirmed saved and configured response yields save success. | Browser verification pending. |

| ENG-011 | Save/delete requires page reload; Twilio fields hidden after update | v0.1.41 redraws list after busy state clears; adds in-page refresh; opens account fields for new Twilio Voice API draft, retains popup after save; distinguishes missing capability fields from invalid key. | Browser verification pending; HTTP 417 root cause still unconfirmed. |

| ENG-012 | Two separate saves required for provider and account configuration | v0.1.42 combines them in one UI action, keeps saved credentials when blank and reports partial save without creating another record on retry. | Browser verification pending. |

| ENG-013 | Gemini fields disabled after frontend update | Screenshot shows new key section with old provider metadata, consistent with stale HTTP workers. v0.1.45 checks configuration API revision and displays explicit update requirement. | CLI and HTTP version alignment still to be verified; do not bypass credential authorization. |

| ENG-014 | Gemini key storage rejected | Previous regex rejected AQ. keys; v0.1.46 accepts new format and separates validation from storage errors. Actual submitted key format unknown. | Retest with authorized key. |

| ENG-015 | Saving Settings makes the whole app read-only | Frappe removes a stored Password when the form value is empty, which deleted the licence signing secret. The settings controller now leaves that field alone. | Reproduced and fixed on a v15 test site with a local licensing server. |

| ENG-016 | Site locked out after a lost secret or a lost activation reply | Activation refused every new code. It now accepts one when the site has no usable secret; the licensing server still refuses spent codes. | Verified on the same test site: spent code refused, new code accepted. |

| ENG-017 | Dashboard shows fixed text (Twilio, OpenAI, "Configuration required") | Cards and the header badge now read the saved providers, AI configuration, licence and call setup. | Checked in the browser, desktop and mobile. |

## Release acceptance

Fresh v15/v16 isolated install, existing site backup/recovery, protected storage, Administrator-only HTTP/CSRF, provider create/edit/delete, masked credential persistence and explicit account verification must pass on actual framework/browser. Keep unresolved issues open. No automatic live calls, customer onboarding or billing.

Existing valid key is preserved. Missing key initialized at install or authorized maintenance only, after checking encrypted DB records and Engage protected files. If key blank/invalid, encrypted data exists, or checks fail, recover original key. Quiesce other application writes; secure site config and DB backup required. Unknown third-party file encryption cannot be inferred from database checks. Never rotate site key automatically.
