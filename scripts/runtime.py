#!/usr/bin/env python3
"""Pinned native Niri/Noctalia build; private compatibility libraries for Ubuntu 24.04."""
import argparse, hashlib, json, os, pathlib, shutil, subprocess, tarfile, urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
LOCK = json.loads((ROOT / 'dependencies.lock.json').read_text())
CACHE = ROOT / '.cache'
SOURCES = LOCK['sources']
ARCHIVES = {**SOURCES, **LOCK['desktop_tools']}

BUILD_PACKAGES = '''build-essential g++-14 clang cmake meson ninja-build pkg-config patchelf
ca-certificates curl git python3 libudev-dev libgbm-dev libxkbcommon-dev libegl-dev
libgles-dev libwayland-dev wayland-protocols libinput-dev libdbus-1-dev libsystemd-dev
libseat-dev libpipewire-0.3-dev libpango1.0-dev libfreetype-dev libfontconfig-dev
libcairo2-dev libharfbuzz-dev libglib2.0-dev libsecret-1-dev libsodium-dev
libpam0g-dev libpolkit-agent-1-dev libpolkit-gobject-1-dev libcurl4-gnutls-dev
libwebp-dev libjxl-dev libsndfile1-dev librsvg2-dev libqalculate-dev libxml2-dev
libmd4c-dev libtomlplusplus-dev libical-dev nlohmann-json3-dev libstb-dev
libjemalloc-dev liblua5.4-dev hwdata liblcms2-dev libxcb-cursor-dev libffi-dev libexpat1-dev'''.split()

def run(args, **kw):
    print('+', ' '.join(map(str, args)), flush=True)
    return subprocess.run(list(map(str, args)), check=True, **kw)

def download(name):
    spec = ARCHIVES[name]
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / (name + '-' + spec['sha256'][:16] + '.tar')
    if not path.exists():
        tmp = path.with_suffix('.download')
        with urllib.request.urlopen(spec['url'], timeout=90) as response, tmp.open('wb') as out:
            shutil.copyfileobj(response, out)
        tmp.replace(path)
    if hashlib.file_digest(path.open('rb'), 'sha256').hexdigest() != spec['sha256']:
        raise ValueError('Checksum mismatch: ' + name)
    return path

def source(name, *, include=()):
    dest = CACHE / ('src-' + name + '-' + ARCHIVES[name]['sha256'][:16])
    if dest.exists():
        return dest
    temp = dest.with_name(dest.name + '.extract')
    if temp.exists(): shutil.rmtree(temp)
    temp.mkdir()
    with tarfile.open(download(name)) as archive:
        members = None
        if include:
            members = [m for m in archive if m.name.partition('/')[2].split('/', 1)[0] in include]
        archive.extractall(temp, members=members, filter='data')
    children = list(temp.iterdir())
    if len(children) != 1 or not children[0].is_dir():
        raise ValueError('Expected one source directory: ' + name)
    children[0].rename(dest)
    temp.rmdir()
    return dest

def build(prefix):
    prefix = prefix.resolve()
    prefix.mkdir(parents=True, exist_ok=True)
    jobs = str(min(int(os.environ.get('NERDI_JOBS', '4')), os.cpu_count() or 2))
    env = dict(os.environ)
    env['CC'], env['CXX'] = 'gcc-14', 'g++-14'
    env['PKG_CONFIG_PATH'] = str(prefix / 'lib/pkgconfig') + ':' + str(prefix / 'share/pkgconfig')
    env['PATH'] = str(prefix / 'bin') + ':' + env.get('PATH', '')
    env['LD_LIBRARY_PATH'] = str(prefix / 'lib')
    env['CFLAGS'] = env['CXXFLAGS'] = '-I' + str(prefix / 'include')
    # Never replace the system's PipeWire/session manager or D-Bus libraries.
    def meson(name, options=()):
        src = source(name); out = src / 'build-nerdi'
        args = ['meson', 'setup', out, src, '--prefix', prefix, '--libdir=lib', '--buildtype=release', '-Dwrap_mode=nodownload', *options]
        if (out / 'build.ninja').exists(): args += ['--reconfigure', '--clearcache']
        run(args, env=env)
        run(['meson', 'compile', '-C', out, '-j', jobs], env=env)
        run(['meson', 'install', '-C', out, '--no-rebuild'], env=env)

    meson('wayland', ['-Ddocumentation=false', '-Dtests=false'])
    meson('wayland-protocols', ['-Dtests=false'])
    meson('libdisplay-info')
    src = source('sdbus-cpp'); out = src / 'build-nerdi'
    run(['cmake', '-S', src, '-B', out, '-GNinja', '-DCMAKE_BUILD_TYPE=Release',
         '-DCMAKE_INSTALL_PREFIX=' + str(prefix), '-DCMAKE_INSTALL_LIBDIR=lib',
         '-DBUILD_CODE_GEN=OFF', '-DBUILD_TESTS=OFF', '-DBUILD_DOC=OFF'], env=env)
    run(['cmake', '--build', out, '-j', jobs], env=env)
    run(['cmake', '--install', out], env=env)
    # WirePlumber 0.5.11 defines spa_json_po only when tools are enabled.
    # A desktop with spa-json-dump installed otherwise enables an unusable POT target.
    po_build = source('wireplumber') / 'po/meson.build'
    guard = 'if python_po.found() and spa_json_dump_po.found()'
    tools_guard = "if get_option('tools') and python_po.found() and spa_json_dump_po.found()"
    text = po_build.read_text()
    if guard in text:
        po_build.write_text(text.replace(guard, tools_guard))
    meson('wireplumber', ['-Ddaemon=false', '-Dtools=false', '-Dtests=false', '-Ddoc=disabled', '-Dsystem-lua=true', '-Dintrospection=disabled'])
    include = prefix / 'include/stb'; include.mkdir(parents=True, exist_ok=True)
    for header in source('stb').glob('*.h'): shutil.copy2(header, include / header.name)
    shutil.copy2(source('stb') / 'deprecated/stb_image_resize2.h', include / 'stb_image_resize2.h')
    meson('noctalia', ['-Dtests=disabled', '-Dnative_optimizations=false'])

    rust = CACHE / ('rust-' + SOURCES['rust']['version'])
    if not (rust / 'bin/cargo').exists():
        run(['sh', source('rust') / 'install.sh', '--prefix=' + str(rust), '--components=rustc,cargo,rust-std-x86_64-unknown-linux-gnu'])
    env['PATH'] = str(rust / 'bin') + ':' + env['PATH']
    env['CARGO_HOME'] = str(CACHE / 'cargo')
    env['CARGO_BUILD_JOBS'] = jobs
    src = source('niri')
    run(['cargo', 'build', '--locked', '--release', '--bin', 'niri'], cwd=src, env=env)
    (prefix / 'bin').mkdir(exist_ok=True)
    shutil.copy2(src / 'target/release/niri', prefix / 'bin/niri')
    src = source('xwayland-satellite')
    run(['cargo', 'build', '--locked', '--release'], cwd=src, env=env)
    shutil.copy2(src / 'target/release/xwayland-satellite', prefix / 'bin/xwayland-satellite')
    for path in [*(prefix / 'bin').glob('*'), *(prefix / 'lib').glob('*.so*'), *(prefix / 'libexec').rglob('*')]:
        if not path.is_file() or path.is_symlink(): continue
        if path.read_bytes()[:4] != b'\x7fELF': continue
        run(['strip', '--strip-unneeded', path])
        rpath = '$ORIGIN' if path.parent == prefix / 'lib' else '$ORIGIN/' + os.path.relpath(prefix / 'lib', path.parent)
        run(['patchelf', '--set-rpath', rpath, path])
    (prefix / 'sources.json').write_text(json.dumps(SOURCES, indent=2) + '\n')
    print('Runtime ready:', prefix)

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prefix', type=pathlib.Path)
    parser.add_argument('--packages', action='store_true')
    args = parser.parse_args()
    if args.packages: print(' '.join(BUILD_PACKAGES))
    elif args.prefix: build(args.prefix)
    else: parser.error('Choose --packages or --prefix')
