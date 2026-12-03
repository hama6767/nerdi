"""Regression checks for selecting expensive CI jobs."""
import copy, importlib.util, json, pathlib, subprocess, tempfile, unittest
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('ci_scope', ROOT / 'scripts/ci-scope.py')
scope = importlib.util.module_from_spec(spec); spec.loader.exec_module(scope)

class ScopeTests(unittest.TestCase):
    def test_lock_changes_select_only_affected_installs(self):
        """共通ツールの固定版更新はビルドを省略し、ソース・CPU変更はビルドを実行"""
        before = json.loads((ROOT / 'dependencies.lock.json').read_text())
        for key, value, expected in (
            ('foundation', dict(before['foundation'], commit='a' * 40), (True, False)),
            ('sources', dict(before['sources'], niri={'version': 'next'}), (False, True)),
            ('architecture', 'aarch64', (False, True)),
            ('unknown', None, (True, True)),
        ):
            with self.subTest(key=key):
                after = copy.deepcopy(before); after[key] = value
                self.assertEqual(scope.lock_scope(before, after), expected)
        self.assertEqual(scope.lock_scope(before, json.loads(json.dumps(before, sort_keys=True))), (False, False))
        self.assertEqual(scope.lock_scope(before, {}), (True, True))

    def test_git_history_and_conservative_fallback(self):
        """整形・判定処理だけの変更はビルドを省略し、Git取得失敗は全項目を実行"""
        with tempfile.TemporaryDirectory() as name:
            repo = pathlib.Path(name)
            def git(*args):
                return subprocess.check_output(['git', '-C', name, *args], text=True, stderr=subprocess.DEVNULL).strip()
            git('init', '-q')
            lock = repo / 'dependencies.lock.json'
            content = (ROOT / 'dependencies.lock.json').read_text(); lock.write_text(content)
            git('add', '.')
            git('-c', 'user.name=CI', '-c', 'user.email=ci@example.invalid', 'commit', '-qm', 'base')
            base = git('rev-parse', 'HEAD')
            lock.write_text(json.dumps(json.loads(content), sort_keys=True))
            git('add', '.')
            git('-c', 'user.name=CI', '-c', 'user.email=ci@example.invalid', 'commit', '-qm', 'format')
            run = subprocess.check_output
            with patch.object(scope.subprocess, 'check_output', side_effect=lambda *a, **kw: run(*a, cwd=name, **kw)):
                self.assertEqual(scope.scope(base), (False, False))
                self.assertEqual(scope.scope('missing-revision'), (True, True))
                self.assertEqual(scope.scope(base, force=True), (True, True))
            (repo / 'scripts').mkdir(); (repo / 'scripts/ci-scope.py').write_text('# changed\n')
            git('add', '.')
            git('-c', 'user.name=CI', '-c', 'user.email=ci@example.invalid', 'commit', '-qm', 'scope')
            with patch.object(scope.subprocess, 'check_output', side_effect=lambda *a, **kw: run(*a, cwd=name, **kw)):
                self.assertEqual(scope.scope(base), (True, False))

if __name__ == '__main__': unittest.main()
