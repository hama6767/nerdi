#!/usr/bin/env python3
"""Small additions around Niri and Noctalia's native desktop features."""
import argparse, fcntl, json, os, pathlib, re, subprocess, sys, time

HOME = pathlib.Path.home()
STATE = HOME / '.local/state/nerdi'
RUNTIME = pathlib.Path(os.environ.get('XDG_RUNTIME_DIR', '/run/user/' + str(os.getuid())))
SESSION_ENTRY = pathlib.Path('/usr/share/wayland-sessions/nerdi.desktop')
SESSION_LAUNCHER = pathlib.Path('/usr/local/bin/nerdi-session')

def command(*args):
    return subprocess.check_output(args, text=True, timeout=10).strip()

def niri(name): return json.loads(command('niri', 'msg', '--json', name))
def shell(*args): return command('noctalia', 'msg', *args)

def focus(direction):
    # Match Overview's native arrow keys without intercepting normal typing.
    scope = 'workspace' if niri('overview-state')['is_open'] else 'monitor'
    command('niri', 'msg', 'action', 'focus-window-or-' + scope + '-' + direction)

def atomic(path, value):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    temp = path.with_suffix('.tmp')
    with temp.open('w') as stream:
        os.fchmod(stream.fileno(), 0o600); json.dump(value, stream)
    temp.replace(path)

def read(path, default):
    try: return json.loads(path.read_text())
    except (OSError, ValueError): return default

def close():
    window = niri('focused-window')
    if not window: return
    path = RUNTIME / 'nerdi-close.json'
    browser = re.search(r'firefox|chromium|chrome|vivaldi|brave|zen-browser|microsoft-edge', window.get('app_id') or '', re.I)
    old = read(path, {})
    now = time.monotonic()
    if browser and not (old.get('id') == window['id'] and 0 <= now - old.get('time', 0) <= 3):
        atomic(path, {'id': window['id'], 'time': now})
        subprocess.run(['notify-send', '-t', '3000', 'ブラウザーを閉じますか？', '3秒以内にもう一度 Super+Q'], check=False)
        return
    path.unlink(missing_ok=True)
    command('niri', 'msg', 'action', 'close-window', '--id', str(window['id']))

def privacy():
    path = STATE / 'privacy.json'
    old = read(path, None)
    black = str(HOME / '.local/share/nerdi/black.png')
    outputs = niri('outputs')
    current = {'default': shell('wallpaper-get'),
               'outputs': {name: shell('wallpaper-get', name) for name in outputs}}
    if not current['default'] or any(not image for image in current['outputs'].values()):
        raise RuntimeError('現在の壁紙を取得できませんでした。壁紙は変更していません。')
    if old and all(image == black for image in [current['default'], *current['outputs'].values()]):
        shell('wallpaper-set', old['default'])
        for output, image in old['outputs'].items():
            if output in outputs: shell('wallpaper-set', output, image)
        path.unlink()
    else:
        # A wallpaper chosen while hidden replaces the stale restore target.
        # Outputs still hidden keep their own previous image.
        if old:
            if current['default'] == black: current['default'] = old['default']
            for output, image in current['outputs'].items():
                if image == black: current['outputs'][output] = old['outputs'].get(output, old['default'])
        atomic(path, current)
        shell('wallpaper-set', black)

def session_issues():
    issues = []
    if not SESSION_ENTRY.is_file() or not os.access(SESSION_LAUNCHER, os.X_OK):
        issues.append('Nerdiのログイン項目が未登録です。sudo python3 scripts/configure-session.py --apply をリポジトリ内で実行してください')
    for name in ('nerdi-session', 'niri-session', 'nerdi-niri'):
        if not os.access(HOME / '.local/bin' / name, os.X_OK):
            issues.append('セッション起動ファイルがありません: ' + name)
    return issues

def doctor():
    import shutil
    missing = session_issues()
    for binary in ('nerdi-terminal', 'nerdi-displays', 'nerdi-screen-recorder', 'wf-recorder', 'pactl', 'dolphin', 'fcitx5-remote'):
        if not shutil.which(binary): missing.append(binary + ': 未導入')
    for binary in ('niri', 'noctalia', 'nvim', 'lazygit', 'lazydon', 'spf', 'atuin'):
        if not shutil.which(binary):
            missing.append(binary); print(binary + ': 未導入'); continue
        result = subprocess.run([binary, '--help' if binary == 'lazydon' else '--version'], capture_output=True, text=True, timeout=15)
        output = (result.stdout or result.stderr).splitlines()
        print(binary + ': ' + (output[0] if output else '終了コード ' + str(result.returncode)))
        if result.returncode: missing.append(binary)
    if missing: raise SystemExit('確認が必要: ' + ', '.join(missing))
    subprocess.run(['niri', 'validate'], check=True)
    subprocess.run(['noctalia', 'config', 'validate'], check=True)

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action', choices=['shell', 'close', 'privacy', 'focus', 'settings', 'doctor', 'ssh', 'rollback'])
    a, rest = p.parse_known_args(argv)
    if a.action == 'focus':
        if rest not in (['up'], ['down']): p.error('focus requires up or down')
        return focus(rest[0])
    if a.action == 'shell':
        if not os.environ.get('NIRI_SOCKET'): raise SystemExit('Start Nerdi from its login session.')
        os.environ.pop('HYPRLAND_INSTANCE_SIGNATURE', None)
        if subprocess.run(['pgrep', '-u', str(os.getuid()), '-x', 'fcitx5'], stdout=subprocess.DEVNULL).returncode:
            subprocess.Popen(['fcitx5', '-d'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        os.execvp('noctalia', ['noctalia'])
    if a.action in ('close', 'privacy'):
        with (RUNTIME / ('nerdi-' + a.action + '.lock')).open('w') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            (close if a.action == 'close' else privacy)()
    elif a.action == 'settings': shell('settings-open')
    elif a.action == 'doctor': doctor()
    elif a.action == 'ssh':
        data = read(STATE / 'installation.json', {})
        sys.path.insert(0, str(pathlib.Path(data['foundation']) / 'home/.config/hypr/scripts'))
        from hyprnerd.github_ssh import main as ssh
        ssh(rest)
    elif a.action == 'rollback':
        data = read(STATE / 'installation.json', {})
        backups = sorted((STATE / 'backups').glob('*/manifest.json'))
        if not backups: raise SystemExit('No backups')
        subprocess.run(['python3', str(pathlib.Path(data['repository']) / 'setup.py'), '--restore', str(backups[-1].parent)], check=True)

if __name__ == '__main__': main()
