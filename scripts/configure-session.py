#!/usr/bin/env python3
"""Register a separate login choice; never restart the active desktop/display manager."""
import argparse, datetime, os, pathlib, shutil, subprocess

FILES = {
    '/usr/local/bin/nerdi-session': (b'#!/bin/sh\nexec "$HOME/.local/bin/nerdi-session" "$@"\n', 0o755),
    '/usr/share/wayland-sessions/nerdi.desktop': (b'[Desktop Entry]\nName=Nerdi (Niri + Noctalia)\nComment=Scrollable desktop\nExec=/usr/local/bin/nerdi-session\nType=Application\nDesktopNames=niri\n', 0o644),
}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true'); a = parser.parse_args()
    if not a.apply:
        print('\n'.join(FILES)); return
    if os.geteuid() != 0: raise SystemExit('Run this system registration step with sudo.')
    backup = pathlib.Path('/var/lib/nerdi/session-backups') / datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
    for name, (content, mode) in FILES.items():
        path = pathlib.Path(name)
        if path.is_file() and not path.is_symlink() and path.read_bytes() == content: continue
        if path.exists() or path.is_symlink():
            dest = backup / path.relative_to('/'); dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, dest, follow_symlinks=False)
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(path.name + '.nerdi-tmp')
        temporary.write_bytes(content); temporary.chmod(mode); temporary.replace(path)
    if pathlib.Path('/run/systemd/system').exists() and not pathlib.Path('/etc/systemd/system/display-manager.service').exists():
        subprocess.run(['systemctl', 'enable', 'sddm.service'], check=True)
    print('Nerdi session registered. No logout or restart performed.')

if __name__ == '__main__': main()
