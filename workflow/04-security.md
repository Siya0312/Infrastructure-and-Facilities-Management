# Security Agent → Reviewer Agent

**PASS for a local classroom demonstration with synthetic data.** Reviewed the revised source and the Test Agent’s record of 25 passing tests (nine original and 16 additional). This was a scoped code review, not a production certification.

## UC-05 • Assign Maintenance Work

- Only administrators and supervisors may assign or reassign. The backend checks the current state, deadline, active account, skill, capacity across buildings and change of assignee. A browser reassignment includes the expected technician. A mismatch returns HTTP 409. This field is optional for API clients, so stale-write protection is partial. Require a record version before multi-user production use.
- A unique ticket reference prevents duplicate orders. The work order update checks the current assignee and status. Reassignment removes the former technician’s access on subsequent reads and writes. Information already displayed cannot be recalled.

## UC-06 • Update Maintenance Status

- Only the current technician can start, block, resume or complete work. Managers verify closure. This is stricter than the plan’s supervisor alternative. The server checks transitions and nonblank notes and rejects progress changes to assignment details. Event, order, ticket and activity changes share one transaction. The rollback test covers a failed audit insertion.
- Task history follows visible tickets and the building filter. The current technician sees earlier events for a reassigned ticket, including prior notes and materials. Only managers receive the campus-wide Activity feed. Reporters receive their own ticket and latest note, including instructions when those are the latest entry. Use shareable notes only.

## Release restrictions

Keep the demo on localhost. Exclude the database, credentials and session data from the archive and Git. Before external use, separate internal notes from reporter updates, add HTTPS and secure cookies, throttle logins and replace plaintext demo password distribution. Confirm that the intended supervisor permissions match the submitted write-up.
