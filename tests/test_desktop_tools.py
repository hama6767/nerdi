import os
import pathlib
import tempfile
import tomllib
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

import setup


class DesktopToolsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = pathlib.Path(temp.name)
        self.home = self.root / 'home'
        self.home.mkdir()
        for attr, value in [('HOME', self.home), ('STATE', self.home / '.state')]:
            patcher = patch.object(setup, attr, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_existing_spf_config(self):
        """既存のspf設定・コメント・テーブルを保ってテーマと透過を更新"""
        original = '''"theme" = 'nord'  # chosen palette
transparent_background = false
editor = "nvim"
[custom]
theme = "unchanged"
'''
        settings = setup.set_spf_setting(original, 'theme', 'tokyonight')
        self.assertEqual(settings, original.replace("'nord'", '"tokyonight"'))
        settings = setup.set_spf_setting(settings, 'transparent_background', True)
        self.assertTrue(tomllib.loads(settings)['transparent_background'])
        self.assertEqual(setup.set_spf_setting(settings, 'theme', 'tokyonight'), settings)
        self.assertEqual(setup.set_spf_setting('[custom]\ntheme = "local"\n', 'theme', 'tokyonight'),
                         'theme = "tokyonight"\n[custom]\ntheme = "local"\n')

    def test_dolphin_menu(self):
        """KDEメニューの継承、既存メニューの保持、最小環境のアプリ検出"""
        system = self.root / 'xdg'
        menus = system / 'menus'
        menus.mkdir(parents=True)
        local = self.home / '.config/menus/applications.menu'
        with patch.dict(os.environ, XDG_CONFIG_DIRS=str(system)), patch.object(setup.shutil, 'which', return_value=None):
            generic = menus / 'applications.menu'
            generic.touch()
            setup.configure_dolphin_menu(setup.Changes())
            self.assertFalse(local.exists())
            generic.unlink()
            plasma = menus / 'plasma-applications.menu'
            plasma.touch()
            changes = setup.Changes()
            setup.configure_dolphin_menu(changes)
            self.assertEqual(ElementTree.parse(local).findtext('MergeFile'), str(plasma))
            setup.restore(changes.folder)
            plasma.unlink()
            setup.configure_dolphin_menu(setup.Changes())
            self.assertIsNotNone(ElementTree.parse(local).find('Include/All'))
            local.write_text('<Menu><Name>Custom</Name></Menu>')
            again = setup.Changes()
            setup.configure_dolphin_menu(again)
            self.assertIsNone(again.folder)
            self.assertEqual(ElementTree.parse(local).findtext('Name'), 'Custom')
