import glob
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / 'render_preview.py'
sys.path.insert(0, str(SCRIPT.parent))
import render_preview as rp  # noqa: E402


class RenderPreview(unittest.TestCase):
    def test_earlier_pages_do_not_survive_a_new_run(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        for name in ('page-01.svg', 'page-07.svg', 'page-03.png', 'part-P1.musicxml'):
            Path(d.name, name).write_text('x', encoding='utf-8')
        self.assertEqual(rp.clear_stale(d.name), 3)
        self.assertEqual(sorted(os.listdir(d.name)), ['part-P1.musicxml'])

    def test_missing_verovio_is_a_message_not_a_traceback(self):
        with mock.patch.dict(sys.modules, {'verovio': None}):
            with self.assertRaises(SystemExit) as cm:
                rp.render_svg('score.musicxml', tempfile.gettempdir())
        self.assertIn('VEROVIO MISSING', str(cm.exception))

    def test_pages_spec(self):
        self.assertEqual(rp.parse_pages('1-3,7'), [1, 2, 3, 7])


if __name__ == '__main__':
    unittest.main()
