# Test Agent → Security Agent

Ran `python -m unittest -v` with FastAPI TestClient and isolated SQLite databases. All 25 tests passed in 5.733 seconds, covering nine original tests and 16 additional tests. See `tests.txt` for the recorded run.

| Case | Verified outcome |
| --- | --- |
| TC-04 | An eligible assignment creates a visible work order and records the actor, deadline and status change. |
| TC-05 | A fourth active order is refused with a reason. Completion releases capacity. |
| TC-06 | An assigned technician's progress update records a timestamp, actor, old and new status, note and materials. |
| TC-07 | Skipping the start step returns HTTP 409 and preserves the ticket, order, events and history. |

Other checks include skill mismatch, deferral, blocked reasons, resumption, reassignment, stale assignee protection, loss of former technician access, building filters, migration, audit rollback and overdue boundaries. The client library emitted a deprecation warning. Browser checks are separate.

Security should review the optional expected technician field and confirm the intended manager access to campus-wide activity.
