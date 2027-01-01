"""Run five fresh Codex tasks in a disposable copy, or verify saved evidence offline."""
from pathlib import Path
import argparse
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
STAGES = [
    ('Planner', 'Inspect the project. Specify acceptance criteria, access rules and migration risks.'),
    ('Developer', 'Implement or reconcile the plan in the Python backend and browser UI. Preserve existing API and data. Document changed files.'),
    ('Test', 'Add tests for the plan, including invalid transitions and permissions. Run python -m unittest -v. Document results. Do not edit production code.'),
    ('Security', 'Read the changes and test log. Review session identity, role and building isolation, data exposure, input checks and atomic writes. Report blocking issues.'),
    ('Reviewer', 'Compare implementation and evidence to every criterion. Record a release decision, remaining limitations and required fixes.')
]

def check(folder, log):
    result = subprocess.run([sys.executable, '-m', 'unittest', '-v'],cwd=folder,
                            stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    print(result.stdout)
    if log:
        log.write_text(result.stdout, encoding='utf-8')
    if result.returncode or 'Ran 0 tests' in result.stdout:
        raise SystemExit('Stopped at test gate. Return the log to development.')

def run(requirement):
    cli = shutil.which('codex')
    if not cli:
        raise SystemExit('Live mode requires an authenticated Codex CLI.')
    work = Path(tempfile.mkdtemp(prefix='IFM-run-'))
    print('Review changes in',work,flush=True)
    for pattern in ('*.py','index.html','requirements.txt'):
        for path in ROOT.glob(pattern):
            if path.name != 'orchestrate.py':
                shutil.copy2(path,work/path.name)
    handoffs = work/'handoffs'
    handoffs.mkdir()
    (handoffs/'task.txt').write_text(requirement,encoding='utf-8')
    for i,(role,task) in enumerate(STAGES,1):
        print(i,role,flush=True)
        out=handoffs/f'{i}-{role}.md'
        prompt=(f'You are the {role} Agent. Read handoffs/task.txt and every previous handoff. '
                f'{task} Do not publish or access credentials. Leave previous handoffs untouched. '
                'Return a concise Markdown handoff. End with exactly PASS or BLOCK on a separate line. '
                'Use BLOCK for any unmet requirement that prevents the next stage.')
        mode='workspace-write' if role in ('Developer','Test') else 'read-only'
        subprocess.run([cli,'exec','--ephemeral','--skip-git-repo-check','--sandbox',mode,
                        '-o',str(out),prompt],cwd=work,check=True)
        if out.read_text(encoding='utf-8').strip().splitlines()[-1:]!=['PASS']:
            raise SystemExit(f'{role} stopped the run. Inspect {out}')
        if role=='Test':
            check(work,handoffs/'tests.txt')
    print('Review the candidate before merging. No files were published.')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--live',metavar='TASK',help='Launch five CLI agents in a temporary copy')
    args=parser.parse_args()
    if args.live:
        run(args.live)
    else:
        for i,(role,_) in enumerate(STAGES,1):
            files=list((ROOT/'workflow').glob(f'{i:02}-*.md'))
            if len(files)!=1 or not files[0].read_text(encoding='utf-8').strip():
                raise SystemExit(f'Missing or ambiguous {role} handoff')
            print(role,files[0].name)
        check(ROOT,None)
        print('Five saved handoffs present. Current tests passed. No new agents invoked.')
