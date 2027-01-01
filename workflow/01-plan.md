# Planner Agent → Developer Agent

Source: Siya Bankar, IFM Assignment 2, §§3.5–3.6, §9.4 rules 1–4 and TC-04–07. Review is a prerequisite. The two services are assignment and maintenance status updates.

## UC-05 · Assign Maintenance Work

- Map the Facilities Manager to authorized management accounts. Only managers change priority, assign or reassign. Require a reviewed, eligible request (Accepted) for initial assignment.
- List active, available staff with suitable category skills. Validate eligibility, assignee, category, availability and target date again when saving. Reject stale changes with an explanation and refresh the details.
- When no suitable staff are available, keep the request queued and record a reason. On assignment, persist the work order, set the request to Assigned and expose the task to its assignee. Reassignment must preserve history and revoke the prior assignee's access.

## UC-06 · Update Maintenance Status

- Show assigned tasks. Permit updates only by the current assignee or an authorized supervisor. Support Assigned → In Progress → Completed and In Progress → Blocked → In Progress. Require a reason for blocking and retain progress notes and optional materials used.
- Keep request, work order and history consistent within one transaction. Record old and new status, actor, timestamp and note on each change. Retain the existing manager closure step. Document how Completed maps to the existing Resolved state.
- Keep old ticket APIs, accounts, records and dashboard filters working. Use repeatable additive setup. Enforce permissions and transitions on the server, including requests made outside the browser.

## Handoff to Test Agent

Check TC-04 (eligible assignment and history), TC-05 (unavailable assignee rejected with reason), TC-06 (valid update and timestamp) and TC-07 (invalid transition leaves status unchanged). Also check wrong category, deferral, reassignment, unauthorized access, blocked reason, resumption, materials, completion, old/new audit fields and the nine existing tests. Pass actual results to Security and Reviewer.
