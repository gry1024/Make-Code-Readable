"""Regression tests for the close-reading editorial checklist."""
import tempfile
import unittest
from pathlib import Path

from mcr.review_notes import review_file


class ReviewNotesTests(unittest.TestCase):
    def test_independent_branch_and_blank_paragraph(self):
        source = "def choose(x):\n    y = x * 2\n\n    if y > 3:\n        return y\n    return 0\n"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "choose.py"
            path.write_text(source, encoding="utf-8")
            missing, broad = review_file(path, [{"lines": [{"n": 1, "end": 5}]}])
            self.assertEqual(missing, [(6, "return 0")])
            self.assertEqual(broad, [(4, 6)])
            missing, broad = review_file(path, [{"lines": [
                {"n": 1, "end": 2}, {"n": 4, "end": 5}, {"n": 6}]}])
            self.assertEqual((missing, broad), ([], []))

    def test_main_guard_does_not_hide_other_operations(self):
        source = '"""A module."""\nimport math\nif __name__ == "__main__":\n    configure(2)\n    main()\n'
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "job.py"
            path.write_text(source, encoding="utf-8")
            self.assertEqual(review_file(path, []), ([(4, "configure(2)")], []))
