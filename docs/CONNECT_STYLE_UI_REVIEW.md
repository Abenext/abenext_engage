# Connect-style UI / basic calling review

Separate branch from production main 0.1.112, not the transfer or multilingual feature branch. First UI slice: live call history search and filters for direction/carrier status, count of loaded records, compact icon actions for existing private artifacts, empty/error/loading feedback. No new provider requests, data export or permission changes. The filter applies to the records returned by the existing bounded history endpoint only. Existing Engage progress and notice mechanisms remain in use. No transfer or licensing changes. Browser review required.

Second UI slice: compact expandable numbered sections for microphone, AI voice, conversation preview, GUI check, speech lab and messaging setup. Live telephone controls and emergency stop stay visible. The four-step call setup strip is guidance only, not fabricated readiness or success status. No change to live runtime or authorization. Incoming/outgoing call tests must be conducted separately, after verifying the exact route and existing grant. No transfer features merged.

Theme aligned to Connect source: navy #000B20, pink #F2115C, primary #C20D49, hover #A90B40, pale pink #FDE7EF, current compact background #f7f8fa and border #e1e6ed. Keep semantic status colors and Connect's intentional soft-blue View action; progress uses brand pink. Browser visual verification pending.
