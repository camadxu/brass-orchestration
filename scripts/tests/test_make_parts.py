import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import make_parts  # noqa: E402

HEAD = ('<score-partwise version="4.0"><work><work-title>Демо</work-title></work>'
        '<part-list>{}</part-list>{}</score-partwise>')
PART = '<part id="{}"><measure number="1"/></part>'
SCORE_PART = '<score-part id="{}"><part-name>{}</part-name>' \
             '<score-instrument id="{}-I1"><instrument-name>X</instrument-name></score-instrument></score-part>'


def score(names):
    ids = list(names)
    return HEAD.format(''.join(SCORE_PART.format(i, n, i) for i, n in names.items()),
                       ''.join(PART.format(i) for i in ids))


class MakeParts(unittest.TestCase):
    def split(self, xml):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        src = Path(d.name, 'score.musicxml')
        src.write_text(xml, encoding='utf-8')
        return make_parts.split(str(src), str(Path(d.name, 'parts')))

    def test_one_file_per_part_keeps_name_and_instrument(self):
        made = self.split(score({'P1': 'Туба', 'P2': 'Бас-тромбон 1'}))
        self.assertEqual([n for n, _ in made], ['Туба', 'Бас-тромбон 1'])
        for (_, dest), pid in zip(made, ('P1', 'P2')):
            root = ET.parse(dest).getroot()
            self.assertEqual([p.get('id') for p in root.findall('part')], [pid])
            self.assertIsNotNone(root.find('part-list/score-part/score-instrument'))
            self.assertIn('Демо', root.findtext('work/work-title'))

    def test_cyrillic_names_do_not_collide(self):
        made = self.split(score({'P1': 'Тромбон 1', 'P2': 'Тромбон 2', 'P3': 'Тромбон 3'}))
        self.assertEqual(len({d for _, d in made}), 3)

    def test_same_names_get_sequential_files(self):
        made = self.split(score({'P1': 'Тромбон', 'P2': 'Тромбон'}))
        self.assertEqual([Path(d).name for _, d in made],
                         ['01_Тромбон.musicxml', '02_Тромбон.musicxml'])

    def test_timewise_is_rejected(self):
        with self.assertRaises(SystemExit):
            self.split('<score-timewise/>')


if __name__ == '__main__':
    unittest.main()
