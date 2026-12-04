"""Use Plasma's explicit XKB settings or let Niri follow systemd-localed."""
import configparser
import io
import json
import subprocess


def read_ini(path):
    ini = configparser.ConfigParser(interpolation=None, strict=False)
    ini.optionxform = str
    ini.read(path)
    return ini


def plasma_xkb(path):
    config = read_ini(path)
    if not config.getboolean('Layout', 'Use', fallback=False):
        return {}
    section = config['Layout']
    if not section.get('LayoutList', '').strip():
        return {}
    return {key: section[setting] for key, setting in
            [('layout', 'LayoutList'), ('variant', 'VariantList'), ('model', 'Model'), ('options', 'Options')]
            if section.get(setting)}


def default_fcitx_layout(xkb):
    layout = xkb.get('layout', '')
    variant = xkb.get('variant', '')
    if not layout:
        try:
            result = subprocess.run(
                ['busctl', '--system', '--json=short', 'get-property', 'org.freedesktop.locale1',
                 '/org/freedesktop/locale1', 'org.freedesktop.locale1', 'X11Layout', 'X11Variant'],
                check=True, capture_output=True, text=True, timeout=5)
            layout, variant = (json.loads(row)['data'] for row in result.stdout.splitlines())
        except (OSError, ValueError, KeyError, subprocess.SubprocessError):
            return ''
    layout, variant = layout.split(',')[0], variant.split(',')[0]
    if layout and variant:
        return f'{layout}-{variant}'
    return layout


def adapt_profile(path, stock_path, layout, previous_layout):
    """Update only a stock Mozc profile or the profile produced on the last install."""
    if not path.is_file() or not layout:
        return None
    profile = read_ini(path)
    stock = read_ini(stock_path)
    for old in ('us', previous_layout):
        if not old:
            continue
        stock['Groups/0']['Default Layout'] = old
        stock['Groups/0/Items/0']['Name'] = 'keyboard-' + old
        if stock == profile:
            if old == layout:
                return path.read_bytes()
            profile['Groups/0']['Default Layout'] = layout
            profile['Groups/0/Items/0']['Name'] = 'keyboard-' + layout
            output = io.StringIO()
            profile.write(output, space_around_delimiters=False)
            return output.getvalue().encode()
    return None

def update_running_group(layout, previous_layout):
    # Fcitx periodically saves its in-memory group back to the profile.
    controller = ['busctl', '--user', '--auto-start=no', '--json=short', 'call',
                  'org.fcitx.Fcitx5', '/controller', 'org.fcitx.Fcitx.Controller1']
    current = subprocess.run(controller + ['InputMethodGroupInfo', 's', 'Default'],
                             capture_output=True, text=True)
    if current.returncode:
        return
    old, entries = json.loads(current.stdout)['data']
    if old in ('us', previous_layout) and old != layout and entries == [['keyboard-' + old, ''], ['mozc', '']]:
        subprocess.run(controller + ['SetInputMethodGroupInfo', 'ssa(ss)', 'Default', layout,
                                     '2', 'keyboard-' + layout, '', 'mozc', ''], check=True)
