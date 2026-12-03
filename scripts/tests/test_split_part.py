import hashlib
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import split_part  # noqa: E402

SCORE = ('<?xml version="1.0" encoding="UTF-8"?><score-partwise version="4.0">'
         '<part-list><score-part id="P1"><part-name>Tuba</part-name></score-part></part-list>'
         '<part id="P1"><measure number="1"><attributes><divisions>1</divisions></attributes>'
         '<note><pitch><step>C</step><octave>4</octave></pitch><duration>4</duration>'
         '<type>whole</type></note></measure></part></score-partwise>')


class SplitPart(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.src = Path(d.name, 'master.musicxml')
        self.src.write_text(SCORE, encoding='utf-8')

    def call(self, *argv):
        old_argv = sys.argv
        try:
            sys.argv = ['split_part.py', *argv]
            with redirect_stdout(StringIO()):
                return split_part.main()
        finally:
            sys.argv = old_argv

    def test_extracts_the_part(self):
        out = Path(self.src.parent, 'part.musicxml')
        self.assertEqual(self.call(str(self.src), 'P1', str(out)), 0)
        self.assertIn('<part-name>Tuba</part-name>', out.read_text(encoding='utf-8'))

    def test_refuses_to_write_over_the_score(self):
        for target in (str(self.src), str(self.src).upper()):
            before = hashlib.sha256(self.src.read_bytes()).hexdigest()
            with self.assertRaises(SystemExit):
                self.call(str(self.src), 'P1', target)
            self.assertEqual(hashlib.sha256(self.src.read_bytes()).hexdigest(), before, target)


if __name__ == '__main__':
    unittest.main()
