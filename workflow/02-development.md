# Developer Agent → Test Agent

Assignment 2 §§3.5–3.6 identifies UC-05 as Assign Maintenance Work and UC-06 as Update Maintenance Status. Acceptance is the prerequisite. Run `python database.py` before starting. Setup adds reviews, work orders and task events, preserving original accounts and tickets. It imports old assignments once and leaves unknown historical instructions empty. It does not reconstruct missing review or event data.

## UC-05

Administrators and supervisors use POST /tickets/{key}. For Accepted requests, staff eligibility requires an active technician account, a matching skill and fewer than three Assigned, In progress or Blocked orders across all buildings. The demo assigns IT to both technicians, AV, Electrical, HVAC and Projector to tech, and Networking, Plumbing and Civil to tech2. Matching ignores case. Unknown categories have no eligible staff. Deferred records a reason and retains Accepted only when no suitable staff are available. Assigned and Reassigned require instructions and a date no earlier than today. Reassigned requires a different eligible person on an Assigned or Blocked job. The optional expected_technician detects changes since the manager opened the form.

## UC-06

Only the current technician can start, block, resume and complete work. Blocking requires a note from Assigned or In progress. Resuming returns to In progress. Resolved means Completed and requires In progress. A manager verifies closure. All updates require a nonblank note. Technicians may include materials.

## Verification handoff

Each event records action, old and new status, actor, UTC timestamp, note, materials, assignee and deadline. Task events, assignment details, ticket and history share one transaction. Check the dashboard's events and orders against building and current assignee filters. Managers also have a campus-wide Activity feed. Verify denials, rollback, reassignment, materials, repeated setup and the original tests.
