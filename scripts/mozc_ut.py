"""Build Ubuntu's matching Mozc server with the four default Mozc-UT dictionaries."""
import bz2
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / 'config/mozc-ut.lock.json'
CACHE = ROOT / '.cache/mozc-ut'
MARKER = Path('/usr/share/doc/mozc-server/nerdi-ut.json')


def merge_words(dictionary, archives):
    """Keep stock entries and use the lowest supplied UT cost for each new spelling."""
    noun_id = next(line.split()[0] for line in (dictionary / 'id.def').read_text().splitlines()
                   if line.split()[1] == '名詞,一般,*,*,*,*,*')
    stock = set()
    for path in dictionary.glob('dictionary[0-9][0-9].txt'):
        with path.open() as stream:
            for line in stream:
                reading, _, _, _, value, *_ = line.rstrip('\n').split('\t')
                stock.add((reading, value))

    extra = {}
    for archive in archives:
        with bz2.open(archive, 'rt', encoding='utf-8') as stream:
            for line in stream:
                reading, _, _, cost, value = line.rstrip('\n').split('\t')
                key = (reading, value)
                if key not in stock and 1 < len(value) <= 25:
                    cost = int(cost)
                    extra[key] = min(extra.get(key, cost), cost)

    with (dictionary / 'dictionary00.txt').open('a') as out:
        for (reading, value), cost in sorted(extra.items()):
            out.write(f'{reading}\t{noun_id}\t{noun_id}\t{cost}\t{value}\n')
    return len(extra)


def run(args, **kwargs):
    subprocess.run(args, check=True, **kwargs)


def digest(path, algorithm='sha256'):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, algorithm).hexdigest()


def dictionary_archives(specs):
    for name, spec in specs.items():
        path = CACHE / f'{name}-{spec["sha256"]}.bz2'
        if not path.is_file() or digest(path) != spec['sha256']:
            partial = path.with_suffix('.download')
            with urllib.request.urlopen(spec['url'], timeout=90) as response, partial.open('wb') as out:
                shutil.copyfileobj(response, out)
            if digest(partial) != spec['sha256']:
                raise ValueError(f'Checksum mismatch for Mozc-UT {name}')
            partial.replace(path)
        yield path


def ubuntu_source(work, version):
    # Use signed source indexes without editing the host's apt sources.
    lists = work / 'lists'
    (lists / 'partial').mkdir(parents=True)
    sources = work / 'sources.list'
    sources.write_text(''.join(
        f'deb-src [signed-by=/usr/share/keyrings/ubuntu-archive-keyring.gpg] '
        f'https://{mirror}.ubuntu.com/ubuntu {suite} main universe\n'
        for mirror, suite in [('archive', 'resolute'), ('archive', 'resolute-updates'),
                              ('security', 'resolute-security')]))
    apt = ['apt-get', '-o', f'Dir::Etc::sourcelist={sources}', '-o', 'Dir::Etc::sourceparts=-',
           '-o', f'Dir::State::lists={lists}', '-o', 'Dir::Cache::pkgcache=',
           '-o', 'Dir::Cache::srcpkgcache=']
    run([*apt, '--error-on=any', 'update'], cwd=work)
    run([*apt, 'source', '--only-source', f'mozc={version}'], cwd=work)
    source, = work.glob('mozc-*/src')
    return source


def build_server(source):
    # Configure the server target only. The distro's default also builds several GUI clients.
    configure = ('import build_mozc as m; '
                 'm.GetGypFileNames = lambda opts: ["server/server.gyp"]; m.main()')
    env = dict(os.environ, GYP_DEFINES='use_libprotobuf=1 use_libabseil=1')
    env['PYTHONPATH'] = os.pathsep.join(filter(None, (str(source), env.get('PYTHONPATH'))))
    gyp = shutil.which('gyp')
    if not gyp:
        raise SystemExit('Install gyp before building Mozc-UT.')
    run(['/usr/bin/python3', '-c', configure, 'gyp', '--noqt',
         '--gypdir=' + str(Path(gyp).parent)], cwd=source, env=env)
    release = source / 'out_linux/Release'
    jobs = max(1, min(int(os.environ.get('NERDI_JOBS', '4')), os.cpu_count() or 1))
    run(['ninja', '-C', release, '-j', str(jobs), 'mozc_server'], env=env)
    binary = release / 'mozc_server'
    run(['strip', '--strip-unneeded', binary])
    return binary


def repack(work, binary, marker, entries, destination):
    # Retain the package version required by fcitx5-mozc's exact dependency.
    run(['apt-get', 'download', 'mozc-server=' + marker['version']], cwd=work)
    stock, = work.glob('mozc-server_*.deb')
    package = work / 'package'
    run(['dpkg-deb', '--raw-extract', stock, package])
    server = package / 'usr/lib/mozc/mozc_server'
    old_size = server.stat().st_size
    shutil.copyfile(binary, server)
    note = package / MARKER.relative_to('/')
    note.write_text(json.dumps({**marker, 'entries': entries}, indent=2) + '\n')
    control = package / 'DEBIAN/control'
    def kib(size):
        return (size + 1023) // 1024
    lines = control.read_text().splitlines()
    for i, line in enumerate(lines):
        if line.startswith('Installed-Size:'):
            size = int(line.split()[1]) + kib(server.stat().st_size) - kib(old_size) + kib(note.stat().st_size)
            lines[i] = f'Installed-Size: {size}'
    control.write_text('\n'.join(lines) + '\n')
    sums = package / 'DEBIAN/md5sums'
    paths = [line.split(maxsplit=1)[1] for line in sums.read_text().splitlines()]
    paths.append(str(note.relative_to(package)))
    sums.write_text(''.join(f'{digest(package / p, "md5")}  {p}\n' for p in paths))
    run(['dpkg-deb', '--root-owner-group', '-Zxz', '--build', package, destination])


def install(*, build_only=False):
    if os.geteuid() == 0:
        raise SystemExit('Build Mozc-UT as your desktop user.')
    import platform
    info = platform.freedesktop_os_release()
    if (info['ID'], info['VERSION_ID'], platform.machine()) != ('ubuntu', '26.04', 'x86_64'):
        raise SystemExit('This Mozc-UT build targets Ubuntu 26.04 x86_64.')
    fields = subprocess.check_output(['dpkg-query', '-W', '-f',
                                      '${db:Status-Status}\t${Version}\t${source:Version}',
                                      'mozc-server'], text=True).split('\t')
    status, version, source_version = fields
    if status != 'installed':
        raise SystemExit('Install fcitx5-mozc and mozc-server first.')
    marker = {'version': version, 'dictionary_lock': digest(LOCK), 'recipe': 1}
    CACHE.mkdir(parents=True, exist_ok=True)
    with (CACHE / 'build.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not build_only and MARKER.is_file() and marker.items() <= json.loads(MARKER.read_text()).items():
            print('Mozc-UT is installed.')
            return
        dest = CACHE / f'mozc-server_{version}_ut-{marker["dictionary_lock"][:12]}-r{marker["recipe"]}_amd64.deb'
        if not dest.is_file():
            if not build_only:
                run(['sudo', 'apt-get', 'install', '-y', '--no-install-recommends', 'build-essential',
                     'dpkg-dev', 'ninja-build', 'gyp', 'libabsl-dev', 'libprotobuf-dev', 'protobuf-compiler',
                     'pkg-config', 'ca-certificates'])
            with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
                work = Path(tmp)
                source = ubuntu_source(work, source_version)
                entries = merge_words(source / 'data/dictionary_oss', dictionary_archives(json.loads(LOCK.read_text())))
                print(f'Building Mozc with {entries:,} additional dictionary entries.', flush=True)
                output = work / 'mozc-ut.deb'
                repack(work, build_server(source), marker, entries, output)
                output.replace(dest)
        if build_only:
            print(dest)
            return
        run(['sudo', 'dpkg', '--refuse-downgrade', '--install', dest])
        if not MARKER.is_file() or not marker.items() <= json.loads(MARKER.read_text()).items():
            raise RuntimeError('The installed Mozc server does not match the requested UT build.')
        print('Mozc-UT installed. Existing input sessions pick it up at the next login.')


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build-only', action='store_true', help='build with existing tools and print the .deb path')
    install(build_only=parser.parse_args().build_only)
