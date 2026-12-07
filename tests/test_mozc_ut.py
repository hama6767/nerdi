"""Verify merging into the distro's dictionary without crowding out stock entries."""
import bz2
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import mozc_ut


class MozcUTTests(unittest.TestCase):
    def test_merge_uses_distro_noun_id_and_preserves_existing_entries(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            (folder / 'id.def').write_text('0 BOS/EOS,*,*,*,*,*,*\n42 名詞,一般,*,*,*,*,*\n')
            initial = 'とうきょう\t4\t8\t1000\t東京\n'
            (folder / 'dictionary00.txt').write_text(initial)
            (folder / 'dictionary01.txt').write_text('きょうと\t4\t8\t1000\t京都\n')
            archives = []
            for n, rows in enumerate([['とうきょう\t0\t0\t20\t東京', 'きょうと\t0\t0\t99\t京都',
                                       'しんご\t0\t0\t9000\t新語'], ['しんご\t0\t0\t8000\t新語']]):
                archive = folder / f'{n}.bz2'
                archive.write_bytes(bz2.compress(('\n'.join(rows) + '\n').encode()))
                archives.append(archive)
            self.assertEqual(mozc_ut.merge_words(folder, archives), 1)
            self.assertEqual((folder / 'dictionary00.txt').read_text(),
                             initial + 'しんご\t42\t42\t8000\t新語\n')
