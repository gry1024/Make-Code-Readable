import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from mcr.__main__ import main


class ReaderCommandTests(unittest.TestCase):
    def test_map_preview_can_be_refreshed(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            root = Path(tmp)
            (root / "main.py").write_text("print('first')", encoding="utf8")
            main([tmp, "--map-only"])
            (root / "main.py").write_text("print('updated')", encoding="utf8")
            main([tmp, "--map-only"])
            html = (root / "reader.html").read_text(encoding="utf8")
            self.assertIn("print('updated')", html)
            self.assertNotIn('"path": "reader.html"', html)

    def test_invalid_input_and_existing_source_leave_files_intact(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stderr(io.StringIO()):
            root = Path(tmp)
            source = root / "index.html"
            source.write_text("<h1>My project</h1>", encoding="utf8")
            for args in ([tmp, "-o", str(source)], [str(root / "missing")]):
                with self.subTest(args=args), self.assertRaises(SystemExit):
                    main(args)
            self.assertEqual(source.read_text(), "<h1>My project</h1>")
            self.assertFalse((root / "missing").exists())
