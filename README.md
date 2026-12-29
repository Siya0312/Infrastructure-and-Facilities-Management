# IFM 22 | Infrastructure and Facilities Management

Local academic prototype for VJTI COCE5031S. The first four High entries after authentication in Chapter 4 of the IFM SRS are Dashboard, Facility Registry, Asset Register and Maintenance Reporting. The maintenance service also supports review, assignment, resolution and closure.

## Run on Windows with Python 3.12

Extract the ZIP. Open PowerShell in IFM22 and run these commands. Use python in place of py if needed.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe database.py
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\python.exe -m uvicorn app:app
```

On macOS/Linux create the environment with python3.12 -m venv .venv and use .venv/bin/python for the next four commands.

Open http://127.0.0.1:8000 in your browser. Local demo credentials are generated once in accounts.txt, next to campus.db. Keep both private. Stop with Ctrl+C. Re-running database.py preserves existing accounts. The tests use a temporary database.

## Demonstration

1. Sign in as admin. Check Facilities and Assets. Add or edit a room and a device. Use All buildings before transferring an asset. The Activity tab lists the last 30 changes across buildings.
2. Sign out. As student, report a projector issue in CS-201, select PR-01 and Urgent. Save the reference. The staff account has its own queue.
3. As supervisor, review and accept with a note. Review again to assign tech with a future due date and instructions.
4. As tech2 check that the job is absent. As tech, start the job and resolve it with a completion note.
5. As supervisor, close the request. As student, verify the final status. The open count excludes resolved, rejected and closed cases.

## Implementation evidence

- app.py provides FastAPI routes. auth.py validates login and roles. services.py implements domain rules. database.py creates SQLite tables. index.html provides the browser interface.
- Compare git diff baseline refactored -- services.py or open evidence/refactor.diff. Both test logs are included. Tags cover the API before adding the UI.
- This is AI-assisted code. The initial explicit SQL implementation illustrates conventional procedural coding. It is not evidence of independent human authorship.

## Independent conventional coding task

If your instructor requires a personally coded component, implement an additional dashboard statistic yourself in services.py, inside dashboard(), after the stats dictionary and before return. Count open jobs with a nonempty due date earlier than today's date. Exclude jobs due today, future jobs, and jobs without a due date. Use the existing filtered opened collection. The UI already renders every stats entry. Add tests for these cases in test_ifm.py. Run the tests, commit your change separately and record your own commit ID and results in the report.

## Publish from the extracted Git folder

The ZIP includes a hidden .git folder. If extraction loses history, use the adjacent IFM22.bundle with git clone IFM22.bundle IFM22-restored and enter that folder. Create an empty GitHub repository named IFM22 with no README or initial commit. Use private visibility and grant your evaluator access if appropriate. Replace YOUR_USERNAME below. Sign in through Git Credential Manager when prompted.

```powershell
git status
git remote add origin https://github.com/YOUR_USERNAME/IFM22.git
git push -u origin main
git push origin --tags
```

Copy the actual repository URL into the Word report. Confirm that the evaluator can access it. Keep the report outside the public repository if it contains personal details.

## Scope

Local demonstration only. A single application hosts the services. One technician assignment is stored on each request. No campus SSO, password recovery, rate limiting, production HTTPS, attachments, booking, external notifications or preventive scheduling. Use synthetic data only.
