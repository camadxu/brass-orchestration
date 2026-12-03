import hashlib
import io
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sibelius_ready as sr  # noqa: E402
import validate_brass  # noqa: E402

XML = ('<?xml version="1.0" encoding="UTF-8"?><score-partwise version="4.0">'
       '<part-list>{}{}</part-list>{}'
       '</score-partwise>')
SP = '<score-part id="{}"><part-name>{}</part-name></score-part>'
PART = '<part id="{}"><measure number="1"><attributes><divisions>1</divisions>{}</attributes>' \
       '<note><pitch><step>C</step><octave>4</octave></pitch><duration>4</duration>' \
       '<type>whole</type></note></measure></part>'
TR = '<transpose><chromatic>{}</chromatic></transpose>'


def score(parts, extra_sp=''):
    return XML.format(''.join(SP.format(i, n) for i, n, _ in parts), extra_sp,
                      ''.join(PART.format(i, tr) for i, _, tr in parts))


class SibeliusReady(unittest.TestCase):
    def work(self, text):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        src = Path(d.name, 'master.musicxml')
        src.write_text(text, encoding='utf-8')
        return src, str(Path(d.name, 'copy.musicxml'))

    def pitches(self, path):
        return [[(n.findtext('pitch/step'), n.findtext('pitch/octave'))
                 for n in p.iter('note')] for p in ET.parse(path).getroot().findall('part')]

    def test_printed_name_alone_is_not_ok(self):
        src, _ = self.build([('P1', 'Tuba', '')])
        rows = sr.inspect(str(src))
        self.assertTrue(any('only the printed part-name' in p for p in rows[0]['problems']))

    def build(self, parts, extra_sp=''):
        return self.work(score(parts, extra_sp))

    def test_write_adds_identity_keeps_master_and_notes(self):
        src, dest = self.build([('P1', 'Туба', ''), ('P2', 'Труба', TR.format(-2)),
                                ('P3', 'Валторна', TR.format(-7))])
        before = hashlib.sha256(src.read_bytes()).hexdigest()
        added, unknown = sr.write_copy(str(src), dest)
        self.assertEqual((len(added), unknown), (3, []))
        self.assertEqual(hashlib.sha256(src.read_bytes()).hexdigest(), before)
        self.assertEqual(self.pitches(str(src)), self.pitches(dest))
        root = ET.parse(dest).getroot()
        names = [sp.findtext('score-instrument/instrument-name') for sp in root.iter('score-part')]
        self.assertEqual(names, ['Tuba', 'Trumpet in Bb', 'Horn in F'])
        sounds = [sp.findtext('score-instrument/instrument-sound') for sp in root.iter('score-part')]
        self.assertEqual(sounds, ['brass.tuba', 'brass.trumpet.bflat', 'brass.french-horn'])
        progs = [sp.findtext('midi-instrument/midi-program') for sp in root.iter('score-part')]
        self.assertEqual(progs, ['58', '56', '60'])
        self.assertEqual(sr.inspect(dest)[0]['problems'], [])
        self.assertNotIn('10', [sp.findtext('midi-instrument/midi-channel') for sp in root.iter('score-part')])

    def test_unknown_name_is_listed_not_guessed(self):
        src, dest = self.build([('P1', 'Мистический инструмент', '')])
        added, unknown = sr.write_copy(str(src), dest)
        self.assertEqual((added, unknown), ([], ['Мистический инструмент']))
        self.assertNotIn('score-instrument', Path(dest).read_text(encoding='utf-8'))

    def test_transpose_not_fitting_the_name_is_caught(self):
        src, _ = self.build([('P1', 'Trumpet in Bb', TR.format(-7))])
        rows = sr.inspect(str(src))
        self.assertTrue(any('does not fit' in p for p in rows[0]['problems']))

    def test_existing_definitions_are_kept(self):
        existing = ('<score-part id="P1"><part-name>Туба</part-name><score-instrument id="P1-X">'
                    '<instrument-name>Tuba</instrument-name></score-instrument></score-part>')
        text = score([], existing) + PART.format('P1', '')
        text = text.replace('</score-partwise>', '') + PART.format('P1', '') + '</score-partwise>'
        src, dest = self.work(text)
        initial_problems = sr.inspect(str(src))[0]['problems']
        self.assertIn('no instrument-sound', initial_problems)
        self.assertIn('no midi-program', initial_problems)
        sr.write_copy(str(src), dest)
        root = ET.parse(dest).getroot()
        self.assertEqual(len(root.find('part-list').findall('score-part')), 1)
        self.assertEqual([sp.get('id') for sp in root.iter('score-instrument')], ['P1-X'])
        problems = sr.inspect(dest)[0]['problems']
        self.assertIn('no instrument-sound', problems)
        self.assertNotIn('no midi-program', problems)

    def test_write_reports_preserved_incomplete_definition(self):
        existing = ('<score-part id="P1"><part-name>Tuba</part-name><score-instrument id="P1-X">'
                    '<instrument-name>Tuba</instrument-name></score-instrument></score-part>')
        text = score([], existing) + PART.format('P1', '')
        text = text.replace('</score-partwise>', '') + PART.format('P1', '') + '</score-partwise>'
        src, dest = self.work(text)
        old_argv = sys.argv
        try:
            sys.argv = ['sibelius_ready.py', str(src), '--write', dest]
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                self.assertEqual(sr.main(), 1)
        finally:
            sys.argv = old_argv
        self.assertIn('PRESERVED INCOMPLETE  Tuba: no instrument-sound', stdout.getvalue())

    def test_check_prints_instrument_sound_and_midi_program(self):
        src, dest = self.build([('P1', 'Tuba', '')])
        sr.write_copy(str(src), dest)
        old_argv = sys.argv
        try:
            sys.argv = ['sibelius_ready.py', dest]
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                self.assertEqual(sr.main(), 0)
        finally:
            sys.argv = old_argv
        self.assertIn('instrument-name=Tuba', stdout.getvalue())
        self.assertIn('instrument-sound=brass.tuba', stdout.getvalue())
        self.assertIn('midi-program=58', stdout.getvalue())

    def test_unpitched_without_midi_unpitched_is_flagged(self):
        text = score([('P1', 'Туба', '')]).replace(
            '<pitch><step>C</step><octave>4</octave></pitch>', '<unpitched/>')
        src, _ = self.work(text)
        self.assertTrue(any('midi-unpitched' in p for p in sr.inspect(str(src))[0]['problems']))

    def cli(self, *argv):
        old_argv = sys.argv
        stdout = io.StringIO()
        try:
            sys.argv = ['sibelius_ready.py', *argv]
            with redirect_stdout(stdout):
                code = sr.main()
        finally:
            sys.argv = old_argv
        return code, stdout.getvalue()

    def test_key_signature_check_matches_written_key(self):
        fifths = '<key><fifths>{}</fifths></key>'
        def key_part(pid, name, chromatic, written_fifths):
            return PART.format(pid, TR.format(chromatic)).replace('<divisions>1</divisions>',
                '<divisions>1</divisions>' + fifths.format(written_fifths))
        for name, chromatic, good, bad in (('Soprano Cornet', 3, 0, 2), ('Alto Horn', -4, 1, 0),
             ('Quart-bass in F', -5, -4, -2)):
            for written, is_bad in ((good, False), (bad, True)):
                text = (XML.format(SP.format('P0', 'Trombone') + SP.format('P1', name),
                                   PART.format('P0', '').replace('<divisions>1</divisions>',
                                       '<divisions>1</divisions>' + fifths.format(-3)),
                                   key_part('P1', name, chromatic, written)))
                src, _ = self.work(text)
                parts, _ = validate_brass.parse(str(src))
                hard, warn, _ = validate_brass.analyse(parts, 'amateur')
                flagged = [w for w in warn if 'key signature' in w]
                self.assertEqual(bool(flagged), is_bad, (name, written))

    def test_write_refuses_to_overwrite_master(self):
        src, _ = self.build([('P1', 'Tuba', '')])
        with self.assertRaises(SystemExit):
            sys.argv = ['sibelius_ready.py', str(src), '--write', str(src)]
            sr.main()

    @unittest.skipUnless(sys.platform == 'win32', 'case-insensitive file names')
    def test_write_refuses_master_spelled_in_another_case(self):
        src, _ = self.build([('P1', 'Tuba', '')])
        before = hashlib.sha256(src.read_bytes()).hexdigest()
        with self.assertRaises(SystemExit):
            self.cli(str(src), '--write', str(src).upper())
        self.assertEqual(hashlib.sha256(src.read_bytes()).hexdigest(), before)

    def test_soprano_cornet_transposes_up_a_minor_third(self):
        for chromatic, bad in ((3, False), (-3, True)):
            src, _ = self.build([('P1', 'Soprano Cornet', TR.format(chromatic))])
            fits = not any('does not fit' in p for p in sr.inspect(str(src))[0]['problems'])
            self.assertEqual(fits, not bad, chromatic)

    def test_write_creates_missing_directory_and_checks_the_copy(self):
        src, _ = self.build([('P1', 'Tuba', '')])
        dest = str(Path(tempfile.gettempdir(), 'bo-sibelius-test', 'deep', 'copy.musicxml'))
        import shutil
        shutil.rmtree(Path(tempfile.gettempdir(), 'bo-sibelius-test'), ignore_errors=True)
        self.addCleanup(shutil.rmtree, Path(tempfile.gettempdir(), 'bo-sibelius-test'), True)
        code, out = self.cli(str(src), '--write', dest)
        self.assertEqual((code, Path(dest).is_file()), (0, True))
        self.assertIn('written:', out)


if __name__ == '__main__':
    unittest.main()
