import tempfile
import unittest
from pathlib import Path

from mcr.book import load_book, load_edition


class PocketFlowBookTests(unittest.TestCase):
    def test_native_multiline_titles_and_more_than_ten_chapters(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / ".mcr/tutorial/zh"
            folder.mkdir(parents=True)
            toc = []
            for i in range(1, 13):
                name = f"{i:02d}_模块.md"
                toc.append(f"{i}. [模块 {i}\n]({name})")
                (folder / name).write_text(
                    "# A chapter\n\n[实现](source:src/a.py#L1-L2)\n"
                    "\n```md\n[not a real link](missing.md)\n```\n", encoding="utf8")
            (folder / "index.md").write_text("\n".join(toc), encoding="utf8")
            book = load_book(root, [{"path":"src/a.py","code":"a\nb\n"}])
            self.assertEqual(len(book["zh"]["chapters"]), 12)
            self.assertEqual(book["zh"]["chapters"][-1]["title"], "模块 12")
            self.assertEqual(book["zh"]["chapters"][0]["refs"][0]["end"], 2)
            with self.assertRaisesRegex(ValueError, "invalid source range"):
                load_edition(folder, {"src/a.py":1})
            (folder / name).write_text("[broken](unknown.md)", encoding="utf8")
            with self.assertRaisesRegex(ValueError, "missing chapter"):
                load_edition(folder, {"src/a.py":2})

    def test_card_only_projects_and_mismatched_editions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertIsNone(load_book(root, []))
            for language, count in (("zh", 1), ("en", 2)):
                folder = root / ".mcr/tutorial" / language
                folder.mkdir(parents=True)
                toc = []
                for n in range(count):
                    toc.append(f"{n+1}. [Concept]({n+1}.md)")
                    (folder / f"{n+1}.md").write_text("# Concept", encoding="utf8")
                (folder / "index.md").write_text("\n".join(toc), encoding="utf8")
            with self.assertRaisesRegex(ValueError, "chapter counts"):
                load_book(root, [])
