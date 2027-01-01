# IFM 22 | Infrastructure and Facilities Management

Local academic prototype for VJTI COCE5031S. The first four High entries after authentication in Chapter 4 of the IFM SRS are Dashboard, Facility Registry, Asset Register and Maintenance Reporting. The maintenance service also supports review, assignment, resolution and closure.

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

1. As **admin**, add room CS-302 (Software Engineering Laboratory, capacity 40) and register AC-102 there as Faulty. If the records already exist, use the existing entries.
2. As **student**, report a cooling problem for AC-102 with Urgent priority. Record the request number.
3. As **supervisor**, accept the request with a note. Review it again, assign it to **tech** and select a future due date.
4. Check that **tech2** cannot see the assignment. As **tech**, mark it In progress, then Resolved with a service note. The open count drops at resolution.
5. As **supervisor**, verify the repair and close the request. As **student**, check the final status and note.
6. As **admin**, separately update the asset condition to Working. Review the Activity tab for the latest 30 changes across buildings.

## Implementation and testing

- `app.py` defines FastAPI routes. `auth.py` handles login and role checks.
- `database.py` creates SQLite tables. `services.py` implements validation, workflow rules and dashboard counts.
- `index.html` provides the browser interface. `reset_demo.py` is a local demo credential reset utility.
- `test_ifm.py` contains nine tests. All nine passed in the recorded run before commit `9eca301`. That run did not specifically verify a past-due open request.

Development included AI assistance. The conventional baseline uses explicit SQL and procedural control flow. The refactoring extracts shared persistence logic while retaining service-specific checks. Run `git diff baseline refactored -- services.py` in a clone with both tags or see `evidence/refactor.diff` and the before and after test logs. The tags cover the API before the browser interface was added.

## Scope

Use synthetic data for local demonstrations. Keep credentials and database files private. Each request supports one assigned technician. Campus SSO, external notifications and production deployment are outside the prototype's scope.
