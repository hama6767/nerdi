#!/usr/bin/env python3
"""Fast checks with a Japanese test inventory, optionally using the real compositors."""
import argparse, ast, hashlib, json, os, pathlib, sys, tomllib, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import setup

def main():
    p = argparse.ArgumentParser(description=__doc__); p.add_argument('--native', action='store_true'); a = p.parse_args()
    rows = []
    def check(label, fn):
        try: fn()
        except Exception:
            rows.append((label, '失敗')); raise
        else: rows.append((label, '成功'))
    try:
        def syntax():
            for path in [ROOT / 'setup.py', *(ROOT / 'scripts').glob('*.py'), *(ROOT / 'tests').glob('*.py')]: ast.parse(path.read_text(), str(path))
            tomllib.loads((ROOT / 'config/noctalia.toml').read_text())
            json.loads((ROOT / 'config/Nerdi.json').read_text())
            lock = json.loads((ROOT / 'dependencies.lock.json').read_text())
            assert len(lock['foundation']['commit']) == 40
            assert all(len(item['sha256']) == 64 for item in lock['sources'].values())
            assert hashlib.sha256((ROOT / 'assets/wallpaper.png').read_bytes()).hexdigest() == '6ea87df130eeb91675eafa7af3748afff62efed71d10347fae2d5b0b430d570b'
        check('Python・TOML・配色・固定依存・壁紙の整合性', syntax)
        suite = unittest.defaultTestLoader.discover(str(ROOT / 'tests'))
        class Result(unittest.TextTestResult):
            def addSuccess(self, test):
                super().addSuccess(test); rows.append((test.shortDescription() or test.id(), '成功'))
            def addFailure(self, test, err):
                super().addFailure(test, err); rows.append((test.shortDescription() or test.id(), '失敗'))
            def addError(self, test, err):
                super().addError(test, err); rows.append((test.shortDescription() or test.id(), '失敗'))
        result = unittest.TextTestRunner(verbosity=2, resultclass=Result).run(suite)
        if not result.wasSuccessful(): raise SystemExit(1)
        if a.native: check('実際のNiri・Noctaliaによる設定検証', setup.validate)
    finally:
        report = '## 検証項目\n\n|項目|結果|\n|---|---|\n' + ''.join('|'+label+'|'+status+'|\n' for label, status in rows)
        print(report)
        if os.environ.get('GITHUB_STEP_SUMMARY'):
            with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as out: out.write(report)

if __name__ == '__main__': main()
