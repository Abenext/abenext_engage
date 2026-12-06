# Connect-style UI / basic calling review

Separate branch from production main 0.1.112, not the transfer or multilingual feature branch. First UI slice: live call history search and filters for direction/carrier status, count of loaded records, compact icon actions for existing private artifacts, empty/error/loading feedback. No new provider requests, data export or permission changes. The filter applies to the records returned by the existing bounded history endpoint only. Existing Engage progress and notice mechanisms remain in use. No transfer or licensing changes. Browser review required.

Second UI slice: compact expandable numbered sections for microphone, AI voice, conversation preview, GUI check, speech lab and messaging setup. Live telephone controls and emergency stop stay visible. The four-step call setup strip is guidance only, not fabricated readiness or success status. No change to live runtime or authorization. Incoming/outgoing call tests must be conducted separately, after verifying the exact route and existing grant. No transfer features merged.

Theme aligned to Connect source: navy #000B20, pink #F2115C, primary #C20D49, hover #A90B40, pale pink #FDE7EF, current compact background #f7f8fa and border #e1e6ed. Keep semantic status colors and Connect's intentional soft-blue View action; progress uses brand pink. Browser visual verification pending.

Shared list controls applied to loaded provider, workflow, automation, knowledge, reports, plans, setup and execution tables: local search/status filters when present, checkbox selection and selected-only review, display-column settings, icon actions retaining original event handlers. Selection is local to the rendered rows and resets when a list reloads. No bulk mutation, export, server search, additional permissions or persistence. Live history retains its specialized direction/status filter. Browser regression review remains required.

AI Agents now includes a saved-agent list with name and Edit actions that open the existing form; no duplicate create/update API. Live History adds row selection and display-column controls without duplicating its specialized search/direction/status filters. All rows and columns are loaded-data views only.

Permanent assets: engage_lists.js and engage_workspace.js; shared style rules consolidated into engage.css. Existing native search controls reused instead of duplicate inputs, and the queue's native state filter is retained. No server core changes.
