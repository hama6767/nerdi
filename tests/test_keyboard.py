import json
import pathlib
import tempfile
import unittest
from unittest.mock import patch

import setup
import keyboard


class KeyboardTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.home = pathlib.Path(directory.name)
        self.kde = self.home / '.config/kxkbrc'
        self.kde.parent.mkdir()
        self.stock = self.home / 'stock'
        self.stock.write_text('[Groups/0]\nDefault Layout=us\nDefaultIM=mozc\n'
                              '[Groups/0/Items/0]\nName=keyboard-us\n'
                              '[Groups/0/Items/1]\nName=mozc\n')
        self.profile = self.home / 'profile'
        self.profile.write_bytes(self.stock.read_bytes())

    def test_plasma_override_and_localed_fallback(self):
        with patch.object(setup, 'HOME', self.home):
            self.assertIn('xkb {}', setup.config_text('niri.kdl'))
            self.kde.write_text('[Layout]\nUse=true\nLayoutList=fi,us\nVariantList=nodeadkeys,\n'
                                'Model=pc105\nOptions=grp:alt_shift_toggle\n')
            settings = setup.config_text('niri.kdl')
            for field in ('layout "fi,us"', 'variant "nodeadkeys,"', 'model "pc105"', 'options "grp:alt_shift_toggle"'):
                self.assertIn(field, settings)
            self.assertEqual(keyboard.default_fcitx_layout(keyboard.plasma_xkb(self.kde)), 'fi-nodeadkeys')
            self.kde.write_text('[Layout]\nUse=false\nLayoutList=us\n')
            self.assertIn('xkb {}', setup.config_text('niri.kdl'))
        with patch.object(keyboard.subprocess, 'run') as bus:
            bus.return_value.stdout = '\n'.join(json.dumps({'data': v}) for v in ('fi', 'nodeadkeys'))
            self.assertEqual(keyboard.default_fcitx_layout({}), 'fi-nodeadkeys')

    def test_migrate_stock_mozc_profile_and_preserve_custom_groups(self):
        updated = keyboard.adapt_profile(self.profile, self.stock, 'fi-nodeadkeys', None)
        self.assertIn(b'Name=keyboard-fi-nodeadkeys', updated)
        self.assertIn(b'DefaultIM=mozc', updated)
        self.profile.write_bytes(b'# Saved by Fcitx\n' + updated)
        self.assertEqual(keyboard.adapt_profile(self.profile, self.stock, 'fi-nodeadkeys', 'fi-nodeadkeys'),
                         self.profile.read_bytes())
        self.assertIn(b'Name=keyboard-de', keyboard.adapt_profile(self.profile, self.stock, 'de', 'fi-nodeadkeys'))
        with self.profile.open('a') as out:
            out.write('[Groups/0/Items/2]\nName=keyboard-se\n')
        self.assertIsNone(keyboard.adapt_profile(self.profile, self.stock, 'de', 'fi-nodeadkeys'))
