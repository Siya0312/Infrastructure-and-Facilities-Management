# IFM 22 | Multi-agent development workflow

This local VJTI COCE5031S project extends maintenance reporting with UC-05 Assign Maintenance Work and UC-06 Update Maintenance Status (Assignment 2, sections 3.5 and 3.6). Previously each update replaced the latest ticket note. A reviewer can now check the original decision and technicians can still see the assignment instructions after posting progress.

## Five-agent workflow

The coordinator handed the same workspace to five specialized AI agents in sequence. Read [the plan](workflow/01-plan.md), [implementation](workflow/02-development.md), [tests](workflow/03-tests.md), [security review](workflow/04-security.md) and [final review](workflow/05-review.md). The coordinator integrated the UI, tested the browser flow and tightened access checks. See [test output](workflow/tests.txt) and [browser result](workflow/browser.txt).

After installation run `python orchestrate.py` to check the saved handoffs and rerun tests offline. This mode does not generate AI output. For a new run, the optional CLI adapter requires a signed-in Codex CLI, shell access and model access. Run it from an activated environment with synthetic data only. It copies source to a temporary folder, starts one fresh CLI process per role and stops on a failed handoff or test. It never automatically merges or pushes. The original run used ChatGPT agent delegation, not the CLI adapter.

```powershell
python orchestrate.py --live "Review the maintenance and work order services, preserve existing behavior and add a regression check for technician isolation."
```

## Existing installations

Stop the server and back up campus.db privately before running database.py. Schema setup is repeatable and retains existing accounts. Earlier tickets with a technician and due date receive orders when applicable. An assignment note can only be recovered while still Assigned. Later legacy orders show blank instructions. Historical review reasons are not fabricated. Use a fresh request to demonstrate both services. Ticket notes can be seen by the reporter, so keep instructions shareable.

## Run on Windows with Python 3.12

Download and extract the repository ZIP or clone the repository. Open PowerShell in the folder containing `app.py` and run the following commands.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe database.py
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\python.exe -m uvicorn app:app
```

On macOS/Linux create the environment with python3.12 -m venv .venv and use .venv/bin/python for the next four commands.

Open http://127.0.0.1:8000 in your browser. Local demo credentials are generated once in accounts.txt, next to campus.db. Keep both private. Stop with Ctrl+C. Re-running database.py preserves existing accounts. The tests use a temporary database.

## Dashboard

Select a building to filter rooms, assets and visible requests. Open requests exclude resolved, rejected and closed tickets. Urgent open counts only urgent tickets in that group. Overdue requests counts open tickets with a due date before today. Tickets due today, due later or missing a due date are excluded.

## Demonstration

1. Sign in as **student**. Report an Urgent issue for CS-201 / PR-01. Use category AV and description "Projector shows no signal". Save the request number.
2. Sign in as **supervisor**. In Reviews open the submission and accept with a reason. This is the UC-04 prerequisite.
3. **UC-05**. Open Work orders. Pick the accepted request, select tech, enter instructions and a future target date. Save. The order gets a WO number. A different available technician may be selected for Assigned or Blocked jobs when the category permits it.
4. **UC-06**. Check that tech2 cannot see the job. As tech open Work orders, select In progress, then Blocked with a reason. Resume with In progress and finish with Completed (Resolved), a completion note and optional materials. Inspect Task history.
5. As supervisor verify and close the order. As student check the closed status. The original activity feed remains campus-wide for managers.
6. For a reassignment example use IT, supported by both accounts. For deferral use an unsupported category such as Landscaping. Choose Keep in queue and record why assignment is pending.

The local demonstration maps supervisor and admin to Facilities Manager and tech accounts to Maintenance Staff. The tech account supports IT, AV, Electrical, HVAC and Projector. The tech2 account supports IT, Networking, Plumbing and Civil. Each account must be active with fewer than three open orders. These are demo choices in services.py, not institutional staffing policies. Users can see the latest note on their own requests. Do not include private information.

## Implementation and testing

- `app.py` defines FastAPI routes. `auth.py` handles login and role checks.
- `database.py` creates SQLite tables. `services.py` implements validation, workflow rules and dashboard counts.
- `index.html` provides the browser interface. `reset_demo.py` is a local demo credential reset utility.
- `test_ifm.py` contains nine tests. All nine passed in the recorded run before commit `9eca301`. The additional tests in `test_agents.py` include past-due open requests, permissions, migration and rollback.

Development included AI assistance. The conventional baseline uses explicit SQL and procedural control flow. The refactoring extracts shared persistence logic while retaining service-specific checks. Run `git diff baseline refactored -- services.py` in a clone with both tags or see `evidence/refactor.diff` and the before and after test logs. The tags cover the API before the browser interface was added.

## Scope

Use synthetic data for local demonstrations. Keep credentials and database files private. Each request supports one assigned technician. Campus SSO, external notifications and production deployment are outside the prototype's scope.
