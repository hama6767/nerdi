#!/usr/bin/env python3
"""Run expensive installs only when their inputs change."""
import json, os, subprocess
from pathlib import Path

def lock_scope(before, after):
    required = {'foundation': dict, 'sources': dict, 'architecture': str}
    if any(not isinstance(lock, dict) or any(not isinstance(lock.get(key), kind)
           for key, kind in required.items()) for lock in (before, after)):
        return True, True
    changed = {key for key in before.keys() | after.keys()
               if key not in before or key not in after or before[key] != after[key]}
    if changed - required.keys():
        return True, True
    return 'foundation' in changed, bool(changed & {'sources', 'architecture'})

def scope(base, force=False):
    if force or not isinstance(base, str) or not base or not base.strip('0'):
        return True, True
    try:
        def git(*args):
            return subprocess.check_output(['git', *args], text=True, stderr=subprocess.DEVNULL)
        files = set(git('diff', '--name-only', '-z', base, 'HEAD').split('\0'))
        if files & {'.github/workflows/ci.yml', 'scripts/ci-apt.py'}:
            return True, True
        foundation = bool(files & {'setup.py', 'scripts/ci-scope.py', 'scripts/mozc_ut.py', 'config/mozc-ut.lock.json'})
        runtime = 'scripts/runtime.py' in files
        if 'dependencies.lock.json' in files:
            old, new = (json.loads(git('show', rev + ':dependencies.lock.json')) for rev in (base, 'HEAD'))
            lock_foundation, lock_runtime = lock_scope(old, new)
            foundation |= lock_foundation
            runtime |= lock_runtime
        return foundation, runtime
    except (OSError, ValueError, subprocess.CalledProcessError):
        return True, True

def main():
    try:
        event = json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())
        base = event.get('pull_request', {}).get('base', {}).get('sha') or event.get('before', '')
    except (OSError, ValueError, KeyError, AttributeError):
        base = ''
    foundation, runtime = scope(base, os.environ.get('GITHUB_EVENT_NAME') == 'workflow_dispatch')
    with open(os.environ['GITHUB_OUTPUT'], 'a') as out:
        out.write('foundation=' + str(foundation).lower() + '\nruntime=' + str(runtime).lower() + '\n')

if __name__ == '__main__': main()
