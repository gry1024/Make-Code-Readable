import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from mcr.__main__ import main
from mcr.annotate import write_notes
from mcr.authoring import AwaitingAnswer
from mcr.build import build
from mcr.documents import parse_table
from mcr.scan import read_source, scan
from mcr.schema import checked_files, validate_document


def annotated(path, values, start=1):
    return dict(file=path, note_zh="说明文件职责", note_en="Describe the file contract",
                blocks=[dict(start=start, end=start+len(values)-1, summary_zh="初始化",
                             summary_en="Initialize values", lines=[
                                 dict(n=i, zh=f"初始化 {v}", en=f"Initialize {v}")
                                 for i, v in enumerate(values, start)])] if values else [])


class CompleteReaderTests(unittest.TestCase):
    def test_unfinished_reader_cannot_replace_a_good_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo/"main.py").write_text("start()\n")
            (repo/"test_main.py").write_text("check()\n")
            (repo/"empty.py").touch()
            notes = repo/".mcr"/"annotations"
            notes.mkdir(parents=True)
            (notes/"main.json").write_text(json.dumps(annotated("main.py", ["start()"])))
            out = repo/"reader.html"
            build(str(repo), notes, str(out), map_only=True)
            old = out.read_bytes()
            with self.assertRaises(ValueError) as failure:
                build(str(repo), notes, str(out))
            self.assertIn("empty.py", str(failure.exception))
            self.assertIn("test_main.py", str(failure.exception))
            self.assertEqual(out.read_bytes(), old)
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as waiting:
                main([tmp])
            self.assertEqual(waiting.exception.code, 3)
            self.assertEqual(out.read_bytes(), old)

    def test_recover_existing_summary_only_annotations(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / "main.py").write_text("start()")
            notes = repo / ".mcr" / "annotations"
            notes.mkdir(parents=True)
            path = notes / "main.py.json"
            path.write_text(json.dumps({"file": "main.py", "blocks": [
                {"start": 1, "end": 1, "summary_en": "Start the worker"}]}))
            with self.assertRaises(AwaitingAnswer):
                write_notes(repo)
            prompt, = (repo / ".mcr" / "pocketflow" / "notes").glob("*.prompt.md")
            self.assertIn("Start the worker", prompt.read_text(encoding="utf8"))
            self.assertNotIn("source_sha256", json.loads(path.read_text()))
            prompt.with_name(prompt.name.replace(".prompt.", ".answer.")).write_text(
                json.dumps(annotated("main.py", ["start()"])))
            write_notes(repo)
            checked_files(repo, notes)

    def test_long_file_resumes_in_windows_and_includes_files_missing_from_old_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            source = [f"n{i} = {i}" for i in range(2005)]
            target = repo/"long.py"
            target.write_text("\n".join(source))
            meta = repo/".mcr"
            meta.mkdir()
            (meta/"manifest.json").write_text('{"batches": [], "oversized_skipped":[{"path":"long.py"}]}')
            with self.assertRaises(AwaitingAnswer):
                write_notes(repo)
            folder = meta/"pocketflow"/"notes"
            first, = folder.glob("*.prompt.md")
            self.assertIn("1–100 of 2005", first.read_text(encoding="utf8"))
            self.assertNotIn("n100 = 100\n", first.read_text(encoding="utf8"))
            first.with_name(first.name.replace(".prompt.", ".answer.")).write_text(json.dumps(annotated("long.py",source[:100])))
            with self.assertRaises(AwaitingAnswer):
                write_notes(repo)
            self.assertFalse(list((meta/"annotations").glob("*.json")))
            self.assertTrue(any("101–200 of 2005" in p.read_text(encoding="utf8") for p in folder.glob("*.prompt.md")))
            import re
            def answer(prompt):
                a, b = map(int, re.search(r"Write only lines (\d+)–(\d+)", prompt).groups())
                return json.dumps(annotated("long.py", source[a-1:b], a))
            with patch("mcr.annotate.responder", return_value=answer):
                self.assertEqual(write_notes(repo), 1)
            self.assertEqual(write_notes(repo), 1)
            checked_files(repo, meta/"annotations")
            target.write_text(target.read_text().replace("n13 = 13\n", "n13 = 99\n"))
            with self.assertRaisesRegex(ValueError, "source changed"):
                checked_files(repo, meta/"annotations")
            (repo/"new.cfg").write_text("mode=full")
            with self.assertRaisesRegex(ValueError, "new.cfg"):
                checked_files(repo, meta/"annotations")

    def test_gaps_core_density_placeholders_and_empty_files(self):
        lines = ["if ready:", "    send()", "", "    commit()"]
        a = annotated("main.py", lines)
        self.assertFalse(validate_document(a, "main.py", lines))
        notes = a["blocks"][0]["lines"]
        notes[:] = [dict(n=1, end=4, zh="一次操作", en="One operation")]
        self.assertIn("at most 2", " ".join(validate_document(a, "main.py", lines)))
        self.assertIn("split distinct paragraphs", " ".join(validate_document(a, "main.py", lines)))
        notes[0].update(end=2)
        self.assertIn("L4", " ".join(validate_document(a, "main.py", lines)))
        notes.append(dict(n=4, zh="待补充", en="TODO"))
        self.assertIn("placeholder", " ".join(validate_document(a, "main.py", lines)))
        self.assertEqual(validate_document(annotated("empty.py", []), "empty.py", []), [])

    def test_tabular_inputs_preserve_physical_lines_encodings_and_empty_cells(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo/"excel.csv").write_bytes('姓名,备注\r\n甲,"两行\r\n文字"\r\n'.encode("utf-16"))
            (repo/"legacy.csv").write_bytes("城市,数量\n北京,7".encode("gb18030"))
            self.assertIn("北京", read_source(repo/"legacy.csv"))
            self.assertEqual(len(scan(repo, 5, 1200)["batches"][0]["files"]), 2)
            self.assertEqual(parse_table(read_source(repo/"excel.csv"), ".csv"),
                             {"rows":[["姓名","备注"], ["甲","两行\n文字"]], "ends":[1,3]})
        self.assertEqual(parse_table('a\tb\nc\t\n', ".tsv")["rows"], [["a","b"],["c",""]])
        self.assertIn("error", parse_table('a,b\n"unfinished', ".csv"))


@unittest.skipUnless(os.environ.get("MCR_BROWSER_CHANNEL"), "requires a Playwright browser")
class PreviewTests(unittest.TestCase):
    def test_markdown_and_csv_offline_navigation(self):
        from playwright.sync_api import expect, sync_playwright
        with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
            from base64 import b64decode
            repo = Path(tmp)/"project"
            repo.mkdir()
            (repo/"data.csv").write_text('name,value\na,"one, two"\nb,"part 1\npart 2"\n' + "x,2\n"*103)
            (repo/"logo.png").write_bytes(b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/aO0AAAAASUVORK5CYII="))
            (repo/"README.md").write_text("# Results\n\n[Data](data.csv)\n\n![Logo](logo.png)\n\n|A|B|\n|--|--|\n|1|2|\n")
            out = Path(tmp)/"reader.html"
            build(str(repo), None, str(out), map_only=True)
            browser = pw.chromium.launch(channel=os.environ["MCR_BROWSER_CHANNEL"])
            for width in (1280,390):
                page = browser.new_page(viewport={"width":width,"height":750}, offline=True)
                page.goto(out.as_uri() + "#file=README.md")
                expect(page.locator(".markdown-document h1")).to_have_text("Results")
                expect(page.locator(".markdown-document table tbody td").first).to_have_text("1")
                self.assertTrue(page.locator("article img").get_attribute("src").startswith("data:image/png;base64,"))
                page.get_by_role("link",name="Data",exact=True).click()
                expect(page.locator(".data-table thead th").nth(1)).to_have_text("name")
                expect(page.locator(".data-table tbody tr").first).to_contain_text("one, two")
                expect(page.locator(".data-table tbody tr")).to_have_count(100)
                page.get_by_role("button",name="下一页").click()
                expect(page.locator(".data-table tbody tr")).to_have_count(5)
                page.get_by_role("button",name="上一页").click()
                page.locator(".data-table tbody tr").nth(1).get_by_role("link").click()
                expect(page.locator(".target-line")).to_have_count(2)
                page.go_back()
                expect(page.locator(".data-table")).to_be_visible()
                page.go_back()
                expect(page.locator(".markdown-document h1")).to_be_visible()
                page.close()
            browser.close()
