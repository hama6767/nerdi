"""Small regression suite for the custom code; upstream features use native validation."""
import importlib.util, json, pathlib, sys, tempfile, tomllib, unittest
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'scripts'))
import setup, cli

class CoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.home = pathlib.Path(self.temp.name)
        for module in (setup, cli):
            for key, value in [('HOME', self.home), ('STATE', self.home / '.state')]:
                change = patch.object(module, key, value); change.start(); self.addCleanup(change.stop)
        change = patch.object(cli, 'RUNTIME', self.home); change.start(); self.addCleanup(change.stop)

    def test_backup_restore_and_idempotence(self):
        """既存ファイルとリンクの復元・再適用時の無変更"""
        (self.home / 'old').write_text('before')
        (self.home / 'link').symlink_to('old')
        changes = setup.Changes()
        for name in ('old', 'link', 'new'): changes.write(name, b'after', 0o755)
        again = setup.Changes(); again.write('old', b'after', 0o755)
        self.assertIsNone(again.folder)
        setup.restore(changes.folder)
        self.assertEqual((self.home / 'old').read_text(), 'before')
        self.assertTrue((self.home / 'link').is_symlink())
        self.assertFalse((self.home / 'new').exists())

    def test_restore_refuses_edits_and_corruption_before_mutation(self):
        """導入後の手編集・破損バックアップを上書きしない"""
        for name in ('a', 'b'): (self.home / name).write_text('before')
        changes = setup.Changes()
        for name in ('a', 'b'): changes.write(name, b'after')
        (self.home / 'b').write_text('user edit')
        with self.assertRaises(RuntimeError): setup.restore(changes.folder)
        self.assertEqual((self.home / 'a').read_text(), 'after')
        (self.home / 'b').write_text('after')
        (changes.folder / 'files/b').write_text('corrupt')
        with self.assertRaises(ValueError): setup.restore(changes.folder)
        self.assertEqual((self.home / 'a').read_text(), 'after')

    def test_local_output_overrides_preserved(self):
        """モニター配置と個別設定を再導入時も保持"""
        (self.home / 'outputs.kdl').write_text('output "DP-1" {}')
        changes = setup.Changes(); changes.write('outputs.kdl', b'', preserve=True)
        self.assertIsNone(changes.folder)

    def test_opacity_install_preserves_state_and_orders_local_rules(self):
        """透過設定を保持し、既存ルールの後に一度だけ読込・再導入と復元にも対応"""
        directory = self.home / '.config/niri'; directory.mkdir(parents=True)
        local = directory / 'local.kdl'; state = directory / 'nerdi-opacity.kdl'
        original = 'include "nerdi-opacity.kdl"\nwindow-rule { opacity 0.9; }\n'
        local.write_text(original); state.write_text('// nerdi-opacity {"terminal":[5,14]}\n')
        changes = setup.Changes(); setup.configure_opacity(changes)
        self.assertEqual(local.read_text(), 'window-rule { opacity 0.9; }\ninclude "nerdi-opacity.kdl"\n')
        self.assertEqual(state.read_text(), '// nerdi-opacity {"terminal":[5,14]}\n')
        plugin = self.home / '.local/share/noctalia/plugins/nerdi-opacity'
        self.assertTrue((plugin / 'plugin.toml').is_file())
        again = setup.Changes(); setup.configure_opacity(again)
        self.assertIsNone(again.folder)
        setup.restore(changes.folder)
        self.assertEqual(local.read_text(), original)
        self.assertEqual(state.read_text(), '// nerdi-opacity {"terminal":[5,14]}\n')

    def test_opacity_panel_manifest_and_bar_action(self):
        """透過パネルの定義・エントリとバーの起動先が一致"""
        plugin = ROOT / 'plugins/nerdi-opacity'
        manifest = tomllib.loads((plugin / 'plugin.toml').read_text())
        config = tomllib.loads((ROOT / 'config/noctalia.toml').read_text())
        self.assertIn(manifest['id'], config['plugins']['enabled'])
        self.assertIn('nerdi-opacity', config['bar']['main']['end'])
        panel = manifest['panel'][0]
        self.assertTrue((plugin / panel['entry']).is_file())
        self.assertEqual(config['widget']['nerdi-opacity']['actions']['left'], 'panel-toggle ' + manifest['id'] + ':' + panel['id'])

    def test_validation_preserves_local_includes_and_symlink_targets(self):
        """追加includeとnwg-displays配置を検証・導入に保持し、元設定とリンク先を変更しない"""
        directory = self.home / '.config/niri'; (directory / 'fragments').mkdir(parents=True)
        (directory / 'local.kdl').write_text('include "nerdi-opacity.kdl"\n')
        (directory / 'nerdi-opacity.kdl').write_text('include "fragments/window.kdl"\n')
        (directory / 'fragments/window.kdl').write_text('window-rule { opacity 0.8; }\n')
        (directory / 'monitor.kdl').write_text('output "DP-1" { position x=1920 y=0; }\n')
        original = self.home / 'original-config.kdl'; original.write_text('include "monitor.kdl"\n')
        (directory / 'config.kdl').symlink_to(original)
        before = {path: setup.signature(path) for path in [original, *directory.rglob('*')] if not path.is_dir()}
        def validate(args):
            if args[0] != 'niri': return
            staged = pathlib.Path(args[-1]).parent
            for name in ('local.kdl', 'nerdi-opacity.kdl', 'fragments/window.kdl', 'monitor.kdl'):
                self.assertEqual((staged / name).read_bytes(), (directory / name).read_bytes())
            self.assertTrue((staged / 'outputs.kdl').exists())
            self.assertFalse((staged / 'config.kdl').is_symlink())
            expected = (ROOT / 'config/niri.kdl').read_text().replace('@HOME@', str(self.home))
            self.assertEqual((staged / 'config.kdl').read_text(), expected)
        with patch.object(setup.runtime, 'run', side_effect=validate) as run:
            setup.validate()
            self.assertEqual(run.call_count, 4)
        self.assertEqual({path: setup.signature(path) for path in before}, before)
        self.assertFalse((directory / 'outputs.kdl').exists())
        original.write_text(setup.config_text('niri.kdl'))
        self.assertEqual(setup.config_text('niri.kdl'), original.read_text())

    @patch.object(cli, 'command')
    @patch.object(cli.subprocess, 'run')
    @patch.object(cli, 'niri')
    @patch.object(cli.time, 'monotonic')
    def test_browser_confirmation_is_window_and_time_specific(self, now, niri, notify, command):
        """ブラウザーの二度押し確認・別ウィンドウ・時間切れ"""
        niri.return_value = {'id': 42, 'app_id': 'firefox'}; now.return_value = 10
        cli.close(); command.assert_not_called(); notify.assert_called_once()
        now.return_value = 11; niri.return_value = {'id': 43, 'app_id': 'google-chrome'}
        cli.close(); command.assert_not_called()
        now.return_value = 15; cli.close(); command.assert_not_called()
        now.return_value = 16; cli.close()
        command.assert_called_once_with('niri', 'msg', 'action', 'close-window', '--id', '43')

    @patch.object(cli, 'command')
    @patch.object(cli, 'niri', return_value={'id': 7, 'app_id': 'kitty'})
    def test_terminal_closes_once(self, niri, command):
        """ターミナルは一度の操作で閉じる"""
        cli.close(); command.assert_called_once()

    @patch.object(cli, 'command')
    @patch.object(cli, 'niri')
    def test_vim_focus_tracks_overview_without_changing_normal_monitor_navigation(self, niri, command):
        """Vim上下操作はOverviewでワークスペース、通常時は隣の画面へ移動"""
        for opened, scope in ((False, 'monitor'), (True, 'workspace')):
            for direction in ('up', 'down'):
                with self.subTest(overview=opened, direction=direction):
                    niri.return_value = {'is_open': opened}
                    cli.main(['focus', direction])
                    niri.assert_called_with('overview-state')
                    command.assert_called_with('niri', 'msg', 'action', 'focus-window-or-' + scope + '-' + direction)

    @patch.object(cli, 'shell')
    @patch.object(cli, 'niri')
    def test_privacy_restores_each_connected_output(self, niri, shell):
        """黒壁紙から各画面の元の壁紙へ復帰・切断画面にも対応"""
        niri.return_value = {'DP-1': {}, 'HDMI-A-1': {}}
        images = {'default': '/wall/current image.png', 'DP-1': '/wall/DP-1.png', 'HDMI-A-1': '/wall/HDMI-A-1.png'}
        def ipc(action, *args):
            if action == 'wallpaper-get': return images[args[0] if args else 'default']
            if len(args) == 1: images.update({key: args[0] for key in images})
            else: images[args[0]] = args[1]
            return 'ok'
        shell.side_effect = ipc
        cli.privacy()
        self.assertTrue((cli.STATE / 'privacy.json').exists())
        shell.reset_mock(); niri.return_value = {'DP-1': {}}
        cli.privacy()
        writes = [call for call in shell.call_args_list if call.args[0] == 'wallpaper-set']
        self.assertEqual(writes, [unittest.mock.call('wallpaper-set', '/wall/current image.png'), unittest.mock.call('wallpaper-set', 'DP-1', '/wall/DP-1.png')])
        self.assertFalse((cli.STATE / 'privacy.json').exists())

    @patch.object(cli, 'shell')
    @patch.object(cli, 'niri', return_value={'DP-1': {}, 'HDMI-A-1': {}})
    def test_privacy_uses_new_selection_and_retains_hidden_monitor(self, niri, shell):
        """黒表示中に選び直した壁紙を保存し、他画面の復元先と失敗時の情報を保持"""
        cli.atomic(cli.STATE / 'privacy.json', {'default': '/wall/old.png', 'outputs': {'DP-1': '/wall/old-DP.png', 'HDMI-A-1': '/wall/HDMI.png'}})
        black = str(self.home / '.local/share/nerdi/black.png')
        def ipc(action, *args):
            if action == 'wallpaper-get': return '/wall/new selection.png' if args == ('DP-1',) else black
            raise RuntimeError('wallpaper service stopped')
        shell.side_effect = ipc
        with self.assertRaises(RuntimeError): cli.privacy()
        self.assertEqual(json.loads((cli.STATE / 'privacy.json').read_text()),
                         {'default': '/wall/old.png', 'outputs': {'DP-1': '/wall/new selection.png', 'HDMI-A-1': '/wall/HDMI.png'}})
        shell.assert_called_with('wallpaper-set', black)

    @patch.object(cli, 'shell', return_value='')
    @patch.object(cli, 'niri', return_value={'DP-1': {}})
    def test_privacy_does_not_replace_missing_wallpaper_with_bundled_image(self, niri, shell):
        """壁紙の取得失敗時は固定画像を復元先にせず変更を中断"""
        with self.assertRaises(RuntimeError): cli.privacy()
        self.assertFalse((cli.STATE / 'privacy.json').exists())
        self.assertTrue(all(call.args[0] == 'wallpaper-get' for call in shell.call_args_list))

    def test_foundation_calls_same_bootstrap_without_current_session_changes(self):
        """Hyprnerdと同じ導入処理・現セッションを再起動しない"""
        (self.home / 'bootstrap.py').write_text(
            'import json, pathlib\nPACKAGES = {"ubuntu": [], "arch": []}\n'
            'def main(args):\n pathlib.Path(__file__).with_name("args.json").write_text(json.dumps(args))\n')
        setup.foundation(self.home, True, True)
        self.assertEqual(json.loads((self.home / 'args.json').read_text()), ['--apply', '--no-session', '--skip-packages', '--skip-plugins'])
        self.assertIn('cmake', setup.shared_bootstrap(self.home).PACKAGES['arch'])
        self.assertIn('cmake', setup.shared_bootstrap(self.home).PACKAGES['ubuntu'])
        self.assertTrue((self.home / '.config/nvim/lua/plugins/nerdi-clangd.lua').is_file())
        self.assertTrue((self.home / '.config/environment.d/60-nerdi-cmake.conf').is_file())

    def test_incomplete_login_registration_is_reported(self):
        """ログイン項目・実行権限の不足を起動可能と判定しない"""
        entry = self.home / 'nerdi.desktop'; launcher = self.home / 'system-launcher'
        with patch.object(cli, 'SESSION_ENTRY', entry), patch.object(cli, 'SESSION_LAUNCHER', launcher):
            self.assertTrue(cli.session_issues())
            entry.write_text('[Desktop Entry]\n')
            paths = [launcher, *(self.home / '.local/bin' / name for name in ('nerdi-session', 'niri-session', 'nerdi-niri'))]
            for path in paths:
                path.parent.mkdir(parents=True, exist_ok=True); path.write_text('#!/bin/sh\n'); path.chmod(0o755)
            self.assertEqual(cli.session_issues(), [])
            launcher.chmod(0o644)
            self.assertTrue(cli.session_issues())

if __name__ == '__main__': unittest.main()
