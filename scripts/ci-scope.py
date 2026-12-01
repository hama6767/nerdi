#!/usr/bin/env python3
"""Run expensive installs only when their inputs change."""
import json, os, subprocess
from pathlib import Path
force = os.environ.get('GITHUB_EVENT_NAME') == 'workflow_dispatch'
event = json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())
base = event.get('pull_request', {}).get('base', {}).get('sha') or event.get('before', '')
if force or not base or not base.strip('0'):
    foundation = runtime = True
else:
    result = subprocess.run(['git', 'diff', '--name-only', base, 'HEAD'], capture_output=True, text=True)
    files = set(result.stdout.splitlines())
    foundation = result.returncode != 0 or bool(files & {'dependencies.lock.json', 'setup.py', '.github/workflows/ci.yml'})
    runtime = result.returncode != 0 or bool(files & {'dependencies.lock.json', 'scripts/runtime.py', '.github/workflows/ci.yml'})
with open(os.environ['GITHUB_OUTPUT'], 'a') as out:
    out.write('foundation=' + str(foundation).lower() + '\nruntime=' + str(runtime).lower() + '\n')
