"""Regression coverage for legacy lessons, grouped explanations and source links."""
import json
import tempfile
import unittest
from pathlib import Path

from mcr.schema import validate_file
from mcr.tutorial import prepare_guides


class GuideTests(unittest.TestCase):
    def test_line_and_range_coverage(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "a.py").write_text("x = (\n    1\n)\n", encoding="utf8")
            target = root / "ann.json"
            def validate(ranges):
                lines = [dict(n=n, zh=f"表达式第 {n} 行", en=f"Expression on line {n}", **end) for n, end in ranges]
                block = dict(start=1, end=3, summary_zh="取值", summary_en="Value", lines=lines)
                target.write_text(json.dumps(dict(file="a.py", note_zh="表达式赋值", note_en="Bind the expression", blocks=[block])), encoding="utf8")
                return validate_file(target, root)
            self.assertEqual(validate([(1, {}), (2, {}), (3, {})]), [])
            self.assertTrue(validate([(1, {"end": 3})]))
            self.assertTrue(validate([]))
            self.assertTrue(validate([(1, {"end": 2})]))
            for bad in [ [(1, {"end": 3}), (2, {})], [(1, {"end": 4})]]:
                with self.subTest(bad=bad):
                    self.assertTrue(validate(bad))

    def test_hover_index_uses_documented_definitions_and_source_evidence(self):
        sources = [dict(path="format.ts", language="typescript", blocks=[], code=(
            "/** Normalize text for lookup. */\nexport function normalize(s: string) { return s.trim(); }\n"
            "/*\nexport function pretend() {}\n*/\nexport class Formatter {\n"
            "  // Apply the lookup format to one name.\n  format(name: string) { return normalize(name); }\n}\n"
            "export const uppercase = (v: string) => v.toUpperCase();\n")),
            dict(path="calc.py", language="python", blocks=[], code=(
                "def double(x):\n    return x * 2\n\nclass Counter:\n"
                "    def read(self):\n        \"\"\"Return the saved count.\"\"\"\n        return self.n\n"))]
        prepare_guides(sources, {})
        self.assertEqual([(s["name"], s["kind"]) for s in sources[0]["symbols"]],
                         [("normalize", "function"), ("Formatter", "class"),
                          ("Formatter.format", "method"), ("uppercase", "function")])
        self.assertIn("Normalize text", sources[0]["symbols"][0]["en"])
        self.assertIn("Apply the lookup", sources[0]["symbols"][2]["en"])
        self.assertIn("x * 2", sources[1]["symbols"][0]["zh"])
        self.assertEqual(sources[1]["symbols"][2]["en"], "Return the saved count.")

    def test_python_file_structure_keeps_scope_and_entry(self):
        code = """from dataclasses import dataclass
from typing import ClassVar
VERSION = 1
@dataclass
class Client:
    timeout: int = 10
    hits: ClassVar[int] = 0
    def send(this, payload):
        if payload:
            this.last = payload
        def helper():
            self.fake = 1
        this.last = None
    @staticmethod
    def static(other):
        other.external = 2
def main():
    local = Client()
if __name__ == "__main__":
    main()
"""
        file = dict(path="cli.py", language="python", code=code, blocks=[])
        prepare_guides([file], {})
        roots = {n["name"]: n for n in file["outline"]}
        self.assertEqual({k:v["kind"] for k,v in roots.items()}, {
            'if __name__ == "__main__"':"entry", "Client":"class", "main":"function", "VERSION":"variable"})
        self.assertEqual(roots['if __name__ == "__main__"']["children"][0]["name"], "main()")
        members = roots["Client"]["children"]
        self.assertEqual([(n["name"], n["kind"]) for n in members], [
            ("timeout","attribute"), ("hits","classvar"), ("send","method"), ("last","attribute"), ("static","method")])
        self.assertEqual(members[2]["children"][0]["name"], "helper")
        self.assertEqual(code.splitlines()[members[3]["start"] - 1].strip(), "this.last = payload")
        self.assertEqual(roots["main"]["children"], [])

    def test_file_structure_handles_declarative_and_document_files(self):
        files = [dict(path="settings.json", language="json", code='{"app":{"port":80}}', blocks=[]),
                 dict(path="cfg.yaml", language="yaml", code="app:\n  title: |\n    literal: text\n  port: 80", blocks=[]),
                 dict(path="README.md", language="markdown", code="# Usage\n```sh\n# hidden\n```\n## Install", blocks=[])]
        prepare_guides(files, {})
        self.assertEqual([n["name"] for n in files[0]["outline"][0]["children"]], ["port"])
        self.assertEqual([n["name"] for n in files[1]["outline"][0]["children"]], ["title","port"])
        self.assertEqual(files[2]["outline"][0]["children"][0]["name"], "Install")

    def test_link_validation_and_symbol_overlay(self):
        file = dict(path="module.py", language="python", blocks=[],
                    code="class A:\n    async def run(self):\n        pass\n",
                    symbols=[dict(name="A.run", start=2, end=3, zh="异步入口", en="Async entry")])
        ref = dict(file="module.py", start=2, end=3, zh="进入方法", en="Enter method")
        title = dict(zh="入口", en="Entry")
        chapter = dict(id="entry", title=title, body=title, refs=[ref])
        guide = dict(chapters=[chapter])
        prepare_guides([file], guide)
        self.assertEqual([s["name"] for s in file["symbols"]], ["A", "A.run"])
        self.assertEqual(file["symbols"][1]["en"], "Async entry")
        for broken in [
            dict(chapters=[dict(chapter, refs=[dict(ref, end=9)])]),
            dict(chapters=[dict(chapter, refs=[dict(ref, file="missing.py")])]),
            dict(chapters=[chapter, chapter]),
            dict(chapters=[chapter], edges=[{"from":"entry", "to":"missing", **title}]),
        ]:
            with self.subTest(broken=broken), self.assertRaises(ValueError):
                prepare_guides([dict(file, symbols=[])], broken)


if __name__ == "__main__":
    unittest.main()
