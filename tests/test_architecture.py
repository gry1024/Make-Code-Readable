import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from mcr.architecture import author_map, repository_map
from mcr.annotate import write_notes
from mcr.build import build, load_payload
from mcr.pocketflow import AwaitingAnswer
from mcr.review_notes import detail_findings
from mcr.scan import scan


class ArchitectureTests(unittest.TestCase):
    def test_unmodelled_polyglot_workspace_and_repeat_build(self):
        with TemporaryDirectory() as directory:
            repo = Path(directory)
            sources = {"packages/a/lib.zig": "pub const answer = 42;",
                       "packages/b/main.tf": 'variable "name" {}', "bin/tool": "#!/bin/sh\necho ok",
                       ".github/workflows/test.yml": "on: push", "README.md": "# Workspace"}
            for name, code in sources.items():
                path = repo / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(code, encoding="utf8")
            (repo / "asset.bin").write_bytes(b"\x00\xff")
            expected = set(sources) | {"asset.bin"}
            self.assertEqual({f["path"] for b in scan(repo, 5, 1200)["batches"] for f in b["files"]}, set(sources))
            out = repo / "exports" / "custom.html"
            out.parent.mkdir()
            build(str(repo), None, str(out), map_only=True)
            payload = load_payload(str(repo), None, str(out), map_only=True)
            model = payload["architecture"]
            self.assertEqual(set(payload["tree"]), expected)
            self.assertEqual({f["path"] for f in payload["files"]}, set(sources))
            self.assertEqual({p for m in model["modules"] for p in m["files"]}, expected)
            self.assertEqual(model["relations"], [])
            expected_dirs = {"packages/", "packages/a/", "packages/b/", "bin/", ".github/", ".github/workflows/"}
            self.assertEqual(set(model["paths"]), expected | expected_dirs)
            self.assertIn("answer", model["paths"]["packages/a/lib.zig"]["en"])
            self.assertIn("BIN", model["paths"]["asset.bin"]["zh"])
            # Generated readers are also ignored when scanning/building a different output.
            self.assertNotIn("exports/custom.html", load_payload(str(repo), None, map_only=True)["tree"])

    def test_source_anchored_map_authored_through_normal_command(self):
        with TemporaryDirectory() as directory:
            repo = Path(directory)
            (repo / "lib.lua").write_text("return {}\n", encoding="utf8")
            (repo / "LICENSE").write_text("Example license\n", encoding="utf8")
            words = {"zh": "公开接口", "en": "Public API"}
            model = {"summary": words, "modules": [
                {"id": "api", "title": words, "role": words, "paths": ["lib.lua"],
                 "refs": [{"file": "lib.lua", "start": 1, "end": 1, **words}]}], "relations": []}
            with self.assertRaises(AwaitingAnswer):
                author_map(repo)
            prompt, = (repo / ".mcr/pocketflow").glob("*.prompt.md")
            answer = {"summary": words, "paths": {"lib.lua": words, "LICENSE": words}}
            prompt.with_name(prompt.name.replace(".prompt.md",".answer.md")).write_text(json.dumps(answer), encoding="utf8")
            self.assertTrue(author_map(repo).is_file())
            result = load_payload(str(repo), None, map_only=True)["architecture"]
            self.assertEqual(result["paths"], answer["paths"])
            self.assertEqual(author_map(repo), repo / ".mcr/architecture.json")
            legacy = repository_map(repo, ["lib.lua", "LICENSE"], [{"path":"lib.lua","code":"return {}"}], {}, authored=model)
            self.assertEqual(legacy["modules"][0]["refs"], model["modules"][0]["refs"])
            self.assertEqual(legacy["modules"][1]["files"], ["LICENSE"])
            model["modules"][0]["refs"][0]["end"] = 2
            with self.assertRaisesRegex(ValueError, "invalid source range"):
                repository_map(repo, ["lib.lua"], [{"path":"lib.lua","code":"return {}"}], {}, authored=model)
            model["modules"][0]["refs"] = []
            model["relations"] = [{"from":"api","to":"missing",**words}]
            with self.assertRaisesRegex(ValueError, "unknown module"):
                repository_map(repo, ["lib.lua"], [], {}, authored=model)

    def test_path_authoring_upgrades_old_maps_and_checks_every_batch(self):
        with TemporaryDirectory() as directory:
            repo = Path(directory)
            names = {f"part_{i:02}.zig" for i in range(51)}
            for name in names:
                (repo / name).write_text("pub const x = 1;", encoding="utf8")
            meta = repo / ".mcr"
            meta.mkdir()
            words = {"zh": "符号接口", "en": "Symbol interface"}
            old = {"summary": words, "modules": [], "relations": [], "paths": {"removed.zig": words}}
            dest = meta / "architecture.json"
            dest.write_text(json.dumps(old), encoding="utf8")
            seen = set()
            for _ in range(2):
                with self.assertRaises(AwaitingAnswer):
                    author_map(repo)
                pending, = [p for p in (meta / "pocketflow").glob("*.prompt.md")
                            if not p.with_name(p.name.replace(".prompt.md", ".answer.md")).exists()]
                keys = json.loads(pending.read_text(encoding="utf8").split("Paths in this batch:\n")[1])
                seen.update(keys)
                answer = pending.with_name(pending.name.replace(".prompt.md", ".answer.md"))
                answer.write_text(json.dumps({"summary": words, "paths": {}}), encoding="utf8")
                with self.assertRaisesRegex(ValueError, "exactly the requested"):
                    author_map(repo)
                self.assertEqual(json.loads(dest.read_text(encoding="utf8")), old)
                answer.write_text(json.dumps({"summary": words, "paths": dict.fromkeys(keys, words)}), encoding="utf8")
            author_map(repo)
            self.assertEqual(seen, names)
            self.assertEqual(set(json.loads(dest.read_text(encoding="utf8"))["paths"]), names)

    def test_article_cli_resumes_the_shared_architecture_prompt(self):
        with TemporaryDirectory() as directory:
            (Path(directory) / "lib.lua").write_text("return {}\n", encoding="utf8")
            result = subprocess.run([sys.executable, "-m", "mcr.pocketflow", directory],
                                    cwd=Path(__file__).resolve().parents[1], capture_output=True)
            self.assertEqual(result.returncode, 3, result.stderr)
            self.assertEqual(len(list(Path(directory).glob(".mcr/pocketflow/Architecture-*.prompt.md"))), 1)

    def test_review_catches_caption_only_translation_across_operations(self):
        notes = [{"n":1, "end":3, "zh":"处理数据", "en":"The bounds check rejects invalid offsets before the reader consumes the buffer."}]
        warnings = list(detail_findings([1,2,3], [{"lines":notes}]))
        self.assertEqual([(low,high) for low,high,_ in warnings], [(1,3)])
        self.assertIn("(zh)", warnings[0][2])

    def test_annotation_writer_deepens_existing_notes_and_resumes(self):
        with TemporaryDirectory() as directory:
            repo = Path(directory)
            (repo / "main.py").write_text("value = 3 * 4\n", encoding="utf8")
            notes = repo / ".mcr/annotations"
            notes.mkdir(parents=True)
            doc = notes / "existing-name.json"
            draft = {"file":"main.py","language":"python","note_zh":"模块计算乘积","note_en":"Compute the product at import","blocks":[{"start":1,"end":1,
                     "summary_zh":"计算","summary_en":"Calculate","lines":[{"n":1,"zh":"赋值","en":"Assign"}]}]}
            original = json.dumps(draft)
            doc.write_text(original, encoding="utf8")
            with self.assertRaises(AwaitingAnswer):
                write_notes(repo)
            prompt, = (repo / ".mcr/pocketflow/notes").glob("*.prompt.md")
            self.assertIn("value = 3 * 4", prompt.read_text(encoding="utf8"))
            answer = prompt.with_name(prompt.name.replace(".prompt.md",".answer.md"))
            draft["blocks"][0]["end"] = 2
            answer.write_text(json.dumps(draft), encoding="utf8")
            with self.assertRaisesRegex(ValueError, "beyond file length"):
                write_notes(repo)
            self.assertEqual(doc.read_text(encoding="utf8"), original)
            draft["blocks"][0]["end"] = 1
            draft["blocks"][0]["lines"][0].update(zh="三个四相加。\n\n得到 12。", en="Three groups of four.\n\nThe result is 12.")
            answer.write_text(json.dumps(draft), encoding="utf8")
            self.assertEqual(write_notes(repo), 1)
            saved = json.loads(doc.read_text(encoding="utf8"))
            self.assertTrue(saved.pop("source_sha256"))
            self.assertEqual(saved, dict(draft, symbols=[]))
            self.assertEqual(write_notes(repo), 1)
            (repo / "main.py").write_text("value = 3 * 5\n", encoding="utf8")
            with self.assertRaises(AwaitingAnswer):
                write_notes(repo)
