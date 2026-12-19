---
name: orchestrate-sessions
description: Coordinate implementation across multiple agent sessions when the user explicitly requests multi-session orchestration or parallel coding sessions.
---

# Orchestrate sessions

1. Honor the requested session mechanism and model or mode. Verify the actual
   configuration from session metadata; report what cannot be verified.
2. Resolve prerequisites and shared interfaces before dispatch. Use the
   fewest independent, substantial assignments; do dependent work in
   sequence. Give each session exclusive ownership, acceptance checks and a
   stop condition. Assign shared dependencies and integration to one owner.
3. Request one concise completion or blocker report: outcome, changed paths,
   checks, unresolved issues and necessary handoffs. Ask for details only
   when needed; avoid duplicate reports, repeated polling and automatic
   message-limit extensions. Do not relay stale reports as current results.
4. After dispatch, keep the coordinator available for reports; avoid
   synchronous waits or long work that blocks incoming messages. Handle
   queued reports before sending more work. Use short, batched handoffs.
5. Assign exclusive ownership of shared browsers, services and mutable test
   data. Budget CPU and memory; serialize costly checks when constrained.
   Integrate the combined result and validate requested end-to-end behavior
   in logical chunks. Reuse valid check results; rerun only for changed
   inputs or integration risk. Do not equate reports with acceptance.
6. On cancellation, stop or instruct active sessions to stop, cancel pending
   work where supported and verify statuses. Report unconfirmed stops and
   preserve uncommitted work.
