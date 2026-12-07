#!/usr/bin/env python3
"""Install the Nerdi session, preserving Hyprland and sharing its pinned foundation."""
import argparse, datetime, hashlib, importlib.util, json, os, pathlib, platform, re, shlex, shutil, subprocess, sys, tomllib

ROOT = pathlib.Path(__file__).resolve().parent
HOME = pathlib.Path.home()
STATE = HOME / '.local/state/nerdi'
LOCK = json.loads((ROOT / 'dependencies.lock.json').read_text())
sys.path.insert(0, str(ROOT / 'scripts'))
from xml.sax.saxutils import escape
import runtime
import keyboard
import mozc_ut

PACKAGES = {
    'arch': '''niri noctalia xwayland-satellite kitty sddm xdg-desktop-portal-gnome
xdg-desktop-portal-gtk xdg-user-dirs pipewire wireplumber pipewire-pulse
networkmanager bluez bluez-utils upower power-profiles-daemon gnome-keyring
libnotify brightnessctl wl-clipboard fontconfig noto-fonts noto-fonts-cjk
ttf-jetbrains-mono-nerd papirus-icon-theme dolphin python git gtk3 gtk-layer-shell python-gobject
wf-recorder libpulse'''.split(),
    'ubuntu': '''kitty sddm xwayland xdg-desktop-portal-gnome xdg-desktop-portal-gtk
xdg-user-dirs pipewire wireplumber pipewire-pulse network-manager bluez upower
power-profiles-daemon gnome-keyring libnotify-bin brightnessctl wl-clipboard
fontconfig fonts-noto-core fonts-noto-cjk papirus-icon-theme dolphin python3 git gir1.2-gtk-3.0 gir1.2-gtklayershell-0.1 python3-gi
wf-recorder pulseaudio-utils'''.split(),
}

def family():
    values = dict(line.split('=', 1) for line in pathlib.Path('/etc/os-release').read_text().splitlines() if '=' in line)
    ident = values.get('ID', '').strip('"')
    if ident in ('arch', 'cachyos') or 'arch' in values.get('ID_LIKE', '').split(): return 'arch'
    if ident == 'ubuntu' and values.get('VERSION_ID', '').strip('"') in ('24.04', '26.04'): return 'ubuntu'
    raise RuntimeError('Supported: Ubuntu 24.04/26.04, Arch, CachyOS (x86_64)')

def shared():
    """Fetch only the shared tools/config, never the Hyprland desktop installer."""
    spec = LOCK['foundation']; dest = ROOT / '.cache' / ('hyprnerd-' + spec['commit'])
    if not (dest / '.git').exists():
        dest.mkdir(parents=True, exist_ok=True)
        runtime.run(['git', 'init', dest])
        runtime.run(['git', '-C', dest, 'remote', 'add', 'origin', spec['repository']])
    runtime.run(['git', '-C', dest, 'sparse-checkout', 'set', '--no-cone',
                     '/.gitignore', '/bootstrap.py', '/dependencies.lock.json', '/foundation/',
                     '/home/.config/bashrc/', '/home/.config/shell/',
                     '/home/.config/hypr/scripts/hyprnerd/', '/scripts/configure-login.py',
                     '/scripts/check-foundation.py', '/scripts/check-spf.py',
                     '/home/.local/share/fonts/kool-reference/'])
    head = subprocess.run(['git', '-C', str(dest), 'rev-parse', 'HEAD'], capture_output=True, text=True)
    if head.stdout.strip() != spec['commit']:
        runtime.run(['git', '-C', dest, 'fetch', '--depth=1', '--filter=blob:none', 'origin', spec['commit']])
        runtime.run(['git', '-C', dest, 'checkout', '--detach', 'FETCH_HEAD'])
    if subprocess.check_output(['git', '-C', str(dest), 'rev-parse', 'HEAD'], text=True).strip() != spec['commit']:
        raise RuntimeError('Unexpected foundation revision')
    if subprocess.check_output(['git', '-C', str(dest), 'status', '--porcelain'], text=True).strip():
        raise RuntimeError('Shared source has local changes; refusing to execute it')
    return dest

def shared_bootstrap(source):
    spec = importlib.util.spec_from_file_location('nerdi_shared_bootstrap', source / 'bootstrap.py')
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    # CachyOS uses the identical Arch package/tool path.
    module.os_family = family
    for package_list in module.PACKAGES.values():
        if 'cmake' not in package_list:
            package_list.append('cmake')
    return module

def foundation(source, skip_packages=False, skip_plugins=False):
    module = shared_bootstrap(source)
    module.main(['--apply', '--no-session', *(['--skip-packages'] if skip_packages else []), *(['--skip-plugins'] if skip_plugins else [])])
    changes = Changes()
    configure_cpp(changes)
    if changes.folder:
        print('C/C++ settings backup:', changes.folder)

def signature(path):
    if path.is_symlink(): return {'link': str(path.readlink())}
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None

class Changes:
    def __init__(self): self.folder = None; self.files = {}; self.after = {}
    def write(self, relative, data, mode=0o644, preserve=False):
        path = HOME / relative
        if preserve and (path.exists() or path.is_symlink()): return
        if not path.is_symlink() and path.is_file() and path.read_bytes() == data and path.stat().st_mode & 0o777 == mode: return
        if path.is_dir() and not path.is_symlink(): raise RuntimeError('Expected file: ' + str(path))
        if self.folder is None:
            self.folder = STATE / 'backups' / datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
            self.folder.mkdir(parents=True, mode=0o700)
        if relative not in self.files:
            self.files[relative] = signature(path)
            if self.files[relative] is not None:
                backup = self.folder / 'files' / relative; backup.parent.mkdir(parents=True, exist_ok=True)
                if path.is_symlink(): backup.symlink_to(path.readlink())
                else: shutil.copy2(path, backup)
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(path.name + '.nerdi-tmp')
        temporary.write_bytes(data); temporary.chmod(mode); temporary.replace(path)
        self.record(relative)

    def record(self, relative):
        self.after[relative] = signature(HOME / relative)
        (self.folder / 'manifest.json').write_text(json.dumps({'home': str(HOME), 'before': self.files, 'after': self.after}, indent=2) + '\n')

def restore(directory):
    data = json.loads((directory / 'manifest.json').read_text())
    if data['home'] != str(HOME): raise RuntimeError('Backup belongs to a different home')
    for rel, expected in data['after'].items():
        if pathlib.PurePath(rel).is_absolute() or '..' in pathlib.PurePath(rel).parts: raise ValueError('Unsafe backup path')
        if signature(HOME / rel) != expected: raise RuntimeError('Changed since installation: ' + rel)
    for rel, old in data['before'].items():
        if rel not in data['after']: raise ValueError('Incomplete backup manifest')
        if old is not None and signature(directory / 'files' / rel) != old: raise ValueError('Damaged backup: ' + rel)
    for rel, old in data['before'].items():
        path = HOME / rel; path.unlink(missing_ok=True)
        if old is not None:
            backup = directory / 'files' / rel
            if backup.is_symlink(): path.symlink_to(backup.readlink())
            else: shutil.copy2(backup, path)
    print('Restored:', directory.name)

def shell_script(body): return ('#!/bin/sh\nset -eu\n' + body + '\n').encode()

def config_text(name):
    text = (ROOT / 'config' / name).read_text().replace('@HOME@', str(HOME))
    if name == 'niri.kdl':
        xkb = keyboard.plasma_xkb(HOME / '.config/kxkbrc')
        if xkb:
            fields = ' '.join(f'{key} {json.dumps(value, ensure_ascii=False)};' for key, value in xkb.items())
            text = text.replace('xkb {}', 'xkb { ' + fields + ' }')
    return text

def local_text():
    current = HOME / '.config/niri/local.kdl'
    text = current.read_text() if current.exists() else '// Local configuration; preserved by setup.\n'
    # Keep opacity overrides after existing local rules, without duplicate includes.
    text = re.sub(r'(?m)^[ \t]*include[ \t]+"nerdi-opacity\.kdl"[ \t]*;?[ \t]*(?://[^\n]*)?$\n?', '', text).rstrip()
    return (text + '\n' if text else '') + 'include "nerdi-opacity.kdl"\n'

def configure_opacity(changes):
    changes.write('.config/niri/nerdi-opacity.kdl', b'// nerdi-opacity {}\n', preserve=True)
    changes.write('.config/niri/local.kdl', local_text().encode())
    plugin = ROOT / 'plugins/nerdi-opacity'
    for path in sorted(plugin.rglob('*')):
        if path.is_file():
            changes.write('.local/share/noctalia/plugins/nerdi-opacity/' + path.relative_to(plugin).as_posix(), path.read_bytes())

def validate():
    # Validate in a disposable directory before changing the user's configuration.
    import tempfile
    with tempfile.TemporaryDirectory(prefix='nerdi-validate-') as name:
        directory = pathlib.Path(name)
        current = HOME / '.config/niri'
        if current.is_dir():
            # Materialize symlinks so replacing managed files cannot change their targets.
            shutil.copytree(current, directory, dirs_exist_ok=True)
        for src, dst in [('niri.kdl', 'config.kdl'), ('animations.kdl', 'nerdi-animations.kdl'), ('noctalia.toml', 'nerdi.toml')]:
            (directory / dst).write_text(config_text(src))
        (directory / 'outputs.kdl').touch(exist_ok=True)
        (directory / 'local.kdl').write_text(local_text())
        if not (directory / 'nerdi-opacity.kdl').exists():
            (directory / 'nerdi-opacity.kdl').write_bytes(b'// nerdi-opacity {}\n')
        runtime.run(['niri', 'validate', '-c', directory / 'config.kdl'])
        runtime.run(['noctalia', 'config', 'validate', directory / 'nerdi.toml'])
        runtime.run(['noctalia', 'theme', '--theme-json', ROOT / 'config/Nerdi.json', '--dark', '-o', directory / 'palette.json'])
        runtime.run(['noctalia', 'plugins', 'lint', ROOT / 'plugins/nerdi-opacity'])

def configure_displays(changes, source):
    destination = '.local/lib/nerdi/nwg-displays/'
    for path in sorted((source / 'nwg_displays').rglob('*')):
        if path.is_file() and '__pycache__' not in path.parts:
            changes.write(destination + path.relative_to(source).as_posix(), path.read_bytes())
    changes.write(destination + 'LICENSE', (source / 'LICENSE').read_bytes())
    version = LOCK['desktop_tools']['nwg-displays']['version']
    changes.write(destination + f'nwg_displays-{version}.dist-info/METADATA',
                  f'Metadata-Version: 2.1\nName: nwg-displays\nVersion: {version}\n'.encode())
    changes.write('.local/bin/nerdi-displays', shell_script(
        'cd "$HOME/.local/lib/nerdi/nwg-displays"\nexec /usr/bin/python3 -m nwg_displays.main "$@"'), 0o755)
    changes.write('.local/share/applications/nerdi-displays.desktop',
                  (ROOT / 'config/nerdi-displays.desktop').read_bytes())


def configure_dolphin_menu(changes):
    # KService looks for the unprefixed menu outside a Plasma session.
    relative = '.config/menus/applications.menu'
    menu_dirs = [pathlib.Path(path) / 'menus' for path in
                 (os.environ.get('XDG_CONFIG_DIRS') or '/etc/xdg').split(':') if path]
    if not (HOME / relative).exists() and not any((d / 'applications.menu').is_file() for d in menu_dirs):
        kde_menu = next((d / name for d in menu_dirs for name in
                         ('plasma-applications.menu', 'kf5-applications.menu') if (d / name).is_file()), None)
        entries = ('<MergeFile>' + escape(str(kde_menu)) + '</MergeFile>' if kde_menu else
                   '<DefaultAppDirs/><DefaultDirectoryDirs/><Include><All/></Include><DefaultMergeDirs/>')
        menu = '<Menu>\n  <Name>Applications</Name>\n  ' + entries + '\n</Menu>\n'
        changes.write(relative, menu.encode(), preserve=True)
    for name in ('kbuildsycoca6', 'kbuildsycoca5'):
        if shutil.which(name):
            runtime.run([name, '--noincremental'])


def set_spf_setting(text, key, value):
    current = tomllib.loads(text)
    if current.get(key) == value:
        return text
    literal = json.dumps(value)
    if key not in current:
        return f'{key} = {literal}\n' + text
    # Try TOML value boundaries, keeping inline comments and unrelated tables intact.
    assignment = rf"""(?m)^[ \t]*(?:{key}|"{key}"|'{key}')[ \t]*=[ \t]*"""
    value_end = re.compile(r'(?m)[ \t]*(?:#[^\n]*)?$')
    expected = {**current, key: value}
    for match in re.finditer(assignment, text):
        for end in value_end.finditer(text, match.end()):
            candidate = text[:match.end()] + literal + text[end.start():]
            try:
                old_value = tomllib.loads('v = ' + text[match.end():end.start()])
                if old_value == {'v': current[key]} and tomllib.loads(candidate) == expected:
                    return candidate
            except tomllib.TOMLDecodeError:
                continue
    raise ValueError(f'Could not update superfile setting {key}')


def configure_spf(source, changes, *, desktop):
    relative = '.config/superfile/config.toml'
    path = HOME / relative
    text = (path if path.exists() else source / 'foundation/superfile/config.toml').read_text()
    text = set_spf_setting(text, 'theme', 'tokyonight')
    if desktop:
        text = set_spf_setting(text, 'transparent_background', True)
    changes.write(relative, text.encode())


def configure_cpp(changes):
    changes.write('.config/nvim/lua/plugins/nerdi-clangd.lua',
                  (ROOT / 'config/nerdi-clangd.lua').read_bytes())
    changes.write('.config/environment.d/60-nerdi-cmake.conf',
                  b'CMAKE_EXPORT_COMPILE_COMMANDS=${CMAKE_EXPORT_COMPILE_COMMANDS:-ON}\n')


def configure(source, prefix=None):
    display_source = runtime.source('nwg-displays', include=('nwg_displays', 'LICENSE'))
    changes = Changes()
    configure_spf(source, changes, desktop=True)
    for src, dst in [('niri.kdl', '.config/niri/config.kdl'), ('animations.kdl', '.config/niri/nerdi-animations.kdl'),
                     ('noctalia.toml', '.config/noctalia/nerdi.toml'), ('Nerdi.json', '.config/noctalia/palettes/Nerdi.json'),
                     ('kitty.conf', '.config/nerdi/kitty.conf')]:
        changes.write(dst, config_text(src).encode())
    changes.write('.config/niri/outputs.kdl', b'// Local configuration; preserved by setup.\n', preserve=True)
    configure_opacity(changes)
    configure_displays(changes, display_source)
    installation = STATE / 'installation.json'
    previous = json.loads(installation.read_text()) if installation.exists() else {}
    layout = keyboard.default_fcitx_layout(keyboard.plasma_xkb(HOME / '.config/kxkbrc'))
    profile = '.config/fcitx5/profile'
    updated = keyboard.adapt_profile(HOME / profile, source / 'foundation/fcitx5/profile',
                                     layout, previous.get('fcitx_layout'))
    if updated is not None:
        changes.write(profile, updated)
        keyboard.update_running_group(layout, previous.get('fcitx_layout'))
        if profile in changes.files:
            changes.record(profile)  # Fcitx writes its own INI comments when saving a live group.
    for name in ('wallpaper.png', 'black.png'):
        changes.write('.local/share/nerdi/' + name, (ROOT / 'assets' / name).read_bytes())
    changes.write('.local/lib/nerdi/cli.py', (ROOT / 'scripts/cli.py').read_bytes())
    changes.write('.local/bin/nerdi', shell_script('exec python3 "$HOME/.local/lib/nerdi/cli.py" "$@"'), 0o755)
    changes.write('.local/bin/nerdi-terminal', shell_script('exec kitty --config "$HOME/.config/nerdi/kitty.conf" --class nerdi-terminal --single-instance --instance-group nerdi "$@"'), 0o755)
    if prefix:
        for binary in ('niri', 'noctalia', 'xwayland-satellite'):
            extra = ''
            if binary == 'noctalia':
                assets = shlex.quote(str(prefix / 'share/noctalia/assets'))
                extra = 'export NOCTALIA_APP_ASSETS_DIR=' + assets + '\nexport NOCTALIA_LIBRARY_ASSETS_DIR=' + assets + '\nexport NOCTALIA_PAM_HELPER_PATH=' + shlex.quote(str(prefix / 'libexec/noctalia/noctalia-pam-helper')) + '\n'
            changes.write('.local/bin/' + binary, shell_script(extra + 'exec ' + shlex.quote(str(prefix / 'bin' / binary)) + ' "$@"'), 0o755)
    # Upstream systemd session resources; only selected by the Nerdi session.
    niri_source = runtime.source('niri')
    changes.write('.local/bin/niri-session', (niri_source / 'resources/niri-session').read_bytes(), 0o755)
    for name in ('niri.service', 'niri-shutdown.target'):
        text = (niri_source / 'resources' / name).read_text()
        if name == 'niri.service': text = text.replace('ExecStart=niri', 'ExecStart=%h/.local/bin/nerdi-niri')
        changes.write('.config/systemd/user/' + name, text.encode())
    changes.write('.local/bin/nerdi-niri', shell_script('export PATH="$HOME/.local/bin:$PATH"\nexec niri "$@"'), 0o755)
    changes.write('.local/bin/nerdi-session', shell_script('export PATH="$HOME/.local/bin:$PATH"\nexport XDG_CURRENT_DESKTOP=niri XDG_SESSION_TYPE=wayland\nunset HYPRLAND_INSTANCE_SIGNATURE QT_PLUGIN_PATH QT_QPA_PLATFORMTHEME\nexec "$HOME/.local/bin/niri-session" "$@"'), 0o755)
    changes.write('.config/xdg-desktop-portal/niri-portals.conf', (niri_source / 'resources/niri-portals.conf').read_bytes())
    changes.write('.local/share/applications/nerdi-terminal.desktop', b'[Desktop Entry]\nType=Application\nName=Terminal\nExec=nerdi-terminal\nIcon=utilities-terminal\nTerminal=false\nCategories=System;TerminalEmulator;\n')
    changes.write('.local/bin/nerdi-screen-recorder', (ROOT / 'scripts/screen-recorder.py').read_bytes(), 0o755)
    changes.write('.local/share/applications/nerdi-screen-recorder.desktop',
                  (ROOT / 'config/nerdi-screen-recorder.desktop').read_bytes())
    configure_dolphin_menu(changes)
    for p in (source / 'home/.local/share/fonts/kool-reference').glob('*'):
        if p.is_file(): changes.write('.local/share/fonts/kool-reference/' + p.name, p.read_bytes())
    STATE.mkdir(parents=True, exist_ok=True)
    installation.write_text(json.dumps({'repository': str(ROOT), 'foundation': str(source), 'lock': LOCK,
                                        'fcitx_layout': layout if updated is not None else previous.get('fcitx_layout')}, indent=2) + '\n')
    subprocess.run(['fc-cache', '-f'], check=False, stdout=subprocess.DEVNULL)
    subprocess.run(['systemctl', '--user', 'daemon-reload'], check=False, capture_output=True)
    print('Desktop backup:', changes.folder or 'unchanged')

def packages(os_id, skip_runtime):
    items = list(PACKAGES[os_id])
    if os_id == 'ubuntu' and not skip_runtime: items += runtime.BUILD_PACKAGES
    return list(dict.fromkeys(items))

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--apply', action='store_true'); p.add_argument('--check', action='store_true')
    p.add_argument('--foundation-only', action='store_true')
    p.add_argument('--skip-packages', action='store_true'); p.add_argument('--skip-runtime', action='store_true')
    p.add_argument('--skip-foundation', action='store_true'); p.add_argument('--skip-plugins', action='store_true')
    p.add_argument('--runtime-prefix', type=pathlib.Path)
    p.add_argument('--restore', type=pathlib.Path)
    a = p.parse_args(argv)
    if a.restore: restore(a.restore); return
    os_id = family()
    if platform.machine() not in ('x86_64', 'amd64'): raise SystemExit('Pinned tools require x86_64')
    print('Nerdi: Niri', LOCK['sources']['niri']['version'], '+ Noctalia', LOCK['sources']['noctalia']['version'])
    print('Shared tools:', LOCK['foundation']['commit'])
    print('System packages:', ' '.join(packages(os_id, a.skip_runtime)))
    with_mozc_ut = (os_id == 'ubuntu' and platform.freedesktop_os_release()['VERSION_ID'] == '26.04'
                    and (a.foundation_only or not a.skip_foundation) and not a.skip_packages)
    if with_mozc_ut:
        print('Japanese input: build the matching Ubuntu Mozc server with the Mozc-UT dictionaries.')
    if not a.apply: print('Read-only plan. Apply with: python3 setup.py --apply'); return
    if os.geteuid() == 0: raise SystemExit('Run as your desktop user. The installer uses sudo only for system packages/session registration.')
    source = shared()
    if a.foundation_only:
        foundation(source, a.skip_packages, a.skip_plugins)
        configure_spf(source, Changes(), desktop=False)
        if with_mozc_ut: mozc_ut.install()
        return
    if not a.skip_packages:
        requested = packages(os_id, a.skip_runtime)
        if not a.skip_foundation: requested = list(dict.fromkeys(requested + shared_bootstrap(source).PACKAGES[os_id]))
        if os_id == 'arch': runtime.run(['sudo', 'pacman', '-Syu', '--needed', '--noconfirm', *requested])
        else:
            runtime.run(['sudo', 'apt-get', 'update'])
            runtime.run(['sudo', 'apt-get', 'install', '-y', '--no-install-recommends', *requested])
    prefix = a.runtime_prefix
    if not a.skip_runtime and os_id == 'ubuntu':
        prefix = prefix or HOME / '.local/opt/nerdi-runtime'
        if not (prefix / 'sources.json').exists() or json.loads((prefix / 'sources.json').read_text()) != LOCK['sources']:
            runtime.build(prefix)
    if prefix: os.environ['PATH'] = str(prefix / 'bin') + ':' + os.environ['PATH']
    validate()
    if not a.skip_foundation: foundation(source, True, a.skip_plugins)
    if with_mozc_ut: mozc_ut.install()
    configure(source, prefix)
    if not a.skip_packages:
        runtime.run(['sudo', 'python3', ROOT / 'scripts/configure-session.py', '--apply'])
        runtime.run(['sudo', 'python3', source / 'scripts/configure-login.py', '--apply'])
    import cli
    issues = cli.session_issues()
    if issues: raise SystemExit('Desktop configured, but login setup is incomplete:\n' + '\n'.join(issues))
    print('Ready. Select Nerdi (Niri + Noctalia) at the next login. Your current session stays running.')

if __name__ == '__main__': main()
