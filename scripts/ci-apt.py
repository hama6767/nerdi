#!/usr/bin/env python3
"""Use Ubuntu's primary HTTPS mirror on disposable GitHub runners."""
import pathlib, re
for path in [pathlib.Path('/etc/apt/sources.list'), *pathlib.Path('/etc/apt/sources.list.d').glob('*.sources'), *pathlib.Path('/etc/apt/sources.list.d').glob('*.list'), *pathlib.Path('/etc/apt').glob('apt-mirrors*.txt')]:
    if path.exists():
        text = path.read_text()
        updated = re.sub(r'https?://[A-Za-z0-9.-]*ec2\.archive\.ubuntu\.com/ubuntu/?', 'https://archive.ubuntu.com/ubuntu/', text)
        if updated != text: path.write_text(updated)
