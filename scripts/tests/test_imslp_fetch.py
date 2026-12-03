import importlib.util
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / 'imslp_fetch.py'
spec = importlib.util.spec_from_file_location('imslp_fetch', SCRIPT)
im = importlib.util.module_from_spec(spec)
spec.loader.exec_module(im)


def block(fid, label, name, size):
    return (f'<div id="IMSLP{fid}" class="we_file"><a href="/images/a/bb/{name}">'
            f'<span class="we_file_dlarrow">&#160;</span></span>{label}</a>'
            f' <span>{size} MB</span></div>')


PAGE = block('11', 'Complete Score', 'score.pdf', '3.5') + block('12', 'Труба 1', 'tr1.pdf', '0.4')


class ImslpFetch(unittest.TestCase):
    def run_main(self, *argv):
        old_argv = sys.argv
        out, err = StringIO(), StringIO()
        try:
            sys.argv = ['imslp_fetch.py', *argv]
            with redirect_stdout(out), redirect_stderr(err), mock.patch.object(im, 'curl', return_value=PAGE):
                code = im.main()
        finally:
            sys.argv = old_argv
        return code, out.getvalue(), err.getvalue()

    def test_page_is_parsed_with_its_labels(self):
        with mock.patch.object(im, 'curl', return_value=PAGE):
            rows = im.list_files('file:///page')
        self.assertEqual([r['label'] for r in rows], ['Complete Score', 'Труба 1'])
        self.assertEqual([r['size_mb'] for r in rows], [3.5, 0.4])

    def test_dry_run_names_a_missing_directory_without_creating_it(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        out = str(Path(d.name, 'not-yet'))
        code, text, _ = self.run_main('u', '--get', 'all', '--out', out, '--dry-run')
        self.assertEqual((code, os.path.exists(out), text.count('  would')), (0, False, 2), text)

    def test_max_mb_skips_large_files(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        code, text, err = self.run_main('u', '--get', 'all', '--out', d.name, '--max-mb', '1')
        self.assertEqual(code, 1)
        self.assertIn('over --max-mb', err)
        self.assertEqual(os.listdir(d.name), [])

    def test_nothing_selected_is_not_a_success(self):
        code, _, err = self.run_main('u', '--get', 'score', '--match', 'nosuchlabel', '--out', '.')
        self.assertEqual(code, 1)
        self.assertIn('nothing selected', err)


if __name__ == '__main__':
    unittest.main()
