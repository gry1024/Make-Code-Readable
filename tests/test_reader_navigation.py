"""Run with MCR_BROWSER_CHANNEL=msedge or chromium and Playwright installed."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from mcr.build import build


@unittest.skipUnless(os.environ.get("MCR_BROWSER_CHANNEL"), "requires a Playwright browser")
class ReaderNavigationTests(unittest.TestCase):
    def test_tutorial_home_and_return_to_citation(self):
        from playwright.sync_api import expect, sync_playwright

        repo = Path(__file__).resolve().parents[1] / "examples" / "demo-project"
        with tempfile.TemporaryDirectory() as directory, sync_playwright() as playwright:
            output = Path(directory) / "reader.html"
            build(str(repo), str(repo / ".mcr" / "annotations"), str(output))
            browser = playwright.chromium.launch(channel=os.environ["MCR_BROWSER_CHANNEL"])
            for width in (1340, 390):
                with self.subTest(width=width):
                    page = browser.new_page(viewport={"width": width, "height": 600}, offline=True)
                    page.goto(output.as_uri())
                    expect(page.locator(".map-node")).to_have_count(5)
                    expect(page.locator(".tree-edges path")).to_have_count(4)
                    leaf = page.locator('.map-node[data-path="task_queue.py"]')
                    leaf.hover()
                    expect(page.locator(".tip-purpose")).to_contain_text("到期时间")
                    leaf.click()
                    expect(page.locator("#structure-back")).to_be_visible()
                    page.locator('.tree-file[data-path="task_queue.py"]').click()
                    expect(page.locator("#file-note")).to_be_visible()
                    note = page.locator('.exp-cell[data-start="64"]')
                    expect(note.locator("p")).to_have_count(2)
                    expect(note.locator("p").last).to_be_visible()
                    page.reload()
                    page.locator("#overview-btn").click()
                    expect(leaf).to_be_visible()
                    page.locator("#lang-toggle").click()
                    leaf.hover()
                    expect(page.locator(".tip-purpose")).to_contain_text("worker threads")
                    page.locator("#lang-toggle").click()
                    page.locator(".board-articles").click()
                    chapter = page.locator(".book-directory ol a").nth(2)
                    chapter.click()
                    if width < 900:
                        page.locator(".book-nav summary").click()
                    page.locator(".book-nav nav a").first.click()
                    expect(page.locator(".book-home")).to_be_visible()

                    chapter.click()
                    page.locator(".book-page figure svg").first.wait_for()
                    citation = page.locator(".book-source").last
                    citation.scroll_into_view_if_needed()
                    offset = citation.evaluate(
                        "a => a.getBoundingClientRect().top - document.querySelector('#content').getBoundingClientRect().top"
                    )
                    citation.click()
                    ref = parse_qs(urlsplit(page.url).fragment)
                    expect(page.locator(".target-line").first).to_have_attribute("data-line", ref["start"][0])
                    passage = page.locator(".passage").filter(has=page.locator(".target-line")).first
                    code = passage.locator(".passage-lines").bounding_box()
                    explanation = passage.locator(":scope > .exp-cell").bounding_box()
                    if width > 900:
                        self.assertAlmostEqual(code["x"] + code["width"], explanation["x"], delta=2)
                        self.assertAlmostEqual(code["y"], explanation["y"], delta=1)
                    else:
                        self.assertGreaterEqual(explanation["y"], code["y"] + code["height"] - 1)
                    page.reload()
                    page.locator("#tutorial-return").click()
                    page.locator(".book-page figure svg").first.wait_for()
                    page.wait_for_function(
                        """offset => {
                            const a = [...document.querySelectorAll('.book-source')].at(-1);
                            const top = document.querySelector('#content').getBoundingClientRect().top;
                            return Math.abs(a.getBoundingClientRect().top - top - offset) < 2;
                        }""",
                        arg=offset,
                    )
                    page.close()
            browser.close()

    def test_sidebar_and_file_board_are_independent(self):
        from playwright.sync_api import expect, sync_playwright

        repo = Path(__file__).resolve().parents[1] / "examples" / "demo-project"
        with tempfile.TemporaryDirectory() as directory, sync_playwright() as playwright:
            out = Path(directory) / "reader.html"
            build(str(repo), None, str(out))
            browser = playwright.chromium.launch(channel=os.environ["MCR_BROWSER_CHANNEL"])
            for width in (1240, 390):
                page = browser.new_page(viewport={"width":width,"height":700}, offline=True)
                page.goto(out.as_uri())
                nav = page.locator("#sidebar")
                expect(nav).to_be_visible()
                expect(page.locator("#board-mode")).to_have_count(0)
                page.locator("#overview-btn").click()
                expect(nav).to_be_visible()
                leaf = page.locator('.map-node[data-path="task_queue.py"]')
                leaf.click()
                expect(nav).to_be_visible()
                expect(page.locator("#reading")).to_be_hidden()
                expect(page.locator('[data-name="类 TaskQueue"]')).to_be_visible()
                expect(page.locator('[data-name="submit()"]')).to_be_visible()
                expect(page.locator('[data-name="_queue"]')).to_be_visible()
                page.locator("#sidebar-collapse").click()
                expect(nav).to_be_hidden()
                page.locator("#structure-back").click()
                expect(leaf).to_be_focused()
                expect(nav).to_be_hidden()
                page.reload()
                expect(nav).to_be_hidden()
                page.locator("#sidebar-toggle").click()
                page.locator('.tree-file[data-path="task_queue.py"]').click()
                expect(page.locator("#reading")).to_be_visible()
                expect(nav).to_be_visible()
                page.locator("#overview-btn").click()
                expect(leaf).to_be_visible()
                expect(nav).to_be_visible()
                # A shared file-board link opens independently; Back finds its parent file.
                page.goto(out.as_uri() + "#outline=frontend.js")
                expect(page.locator('[data-name="类 ApiClient"]')).to_be_visible()
                page.locator("#structure-back").click()
                expect(page.locator('.map-node[data-path="frontend.js"]')).to_be_focused()
                page.close()
            browser.close()

    def test_whiteboard_paths_tooltips_camera_and_touch(self):
        from playwright.sync_api import expect, sync_playwright

        with tempfile.TemporaryDirectory() as directory, sync_playwright() as playwright:
            repo = Path(directory) / "project"
            files = {"src/parse.py": "def parse(text): return text.split()",
                     "tests/parse.py": "def test_parse(): pass",
                     "src/config/data.yml": "mode: words", "README.md": "# Parser"}
            binary = "src/config/sample.bin"
            for path, body in files.items():
                dest = repo / path
                dest.parent.mkdir(exist_ok=True, parents=True)
                dest.write_text(body, encoding="utf8")
            (repo / binary).write_bytes(b"\x00\xff")
            paths = {**dict.fromkeys(files, "解析器文件"), "src/": "解析器实现", "tests/": "解析器测试",
                     "src/config/": "解析器的输入配置", binary: "解析测试使用的二进制样本",
                     "src/parse.py": "从输入文本中拆出词元", "tests/parse.py": "检查解析行为"}
            notes = {p: {"zh": role, "en": "Role of " + p} for p, role in paths.items()}
            (repo / ".mcr").mkdir()
            (repo / ".mcr/architecture.json").write_text(json.dumps({
                "summary": {"zh": "词元解析工具", "en": "Token parser"}, "paths": notes}), encoding="utf8")
            out = Path(directory) / "reader.html"
            build(str(repo), None, str(out), map_only=True)
            browser = playwright.chromium.launch(channel=os.environ["MCR_BROWSER_CHANNEL"])
            page = browser.new_page(viewport={"width": 1050, "height": 670}, offline=True)
            page.goto(out.as_uri())
            node = lambda path: page.locator(f'.map-node[data-path="{path}"]')
            tip = page.locator(".tree-tip")
            self.assertEqual(set(page.locator(".map-node").evaluate_all("ns => ns.map(n => n.dataset.path)")), {""} | paths.keys())
            edges = page.locator(".tree-edges path").evaluate_all("es => es.map(e => [e.dataset.parent,e.dataset.child])")
            self.assertEqual(set(map(tuple, edges)), {(p.rstrip("/").rpartition("/")[0] + "/" if "/" in p.rstrip("/") else "", p) for p in paths})
            for path, role in {"": "词元解析工具", **paths}.items():
                node(path).hover()
                expect(tip.locator(".tip-purpose")).to_have_text(role)
                if path: expect(tip.locator(".tip-path")).to_have_text(path)
            tip.hover()
            expect(tip).to_be_visible()
            page.keyboard.press("Escape")
            expect(tip).to_be_hidden()
            node("src/config/").click()
            expect(node(binary)).to_have_count(0)
            expect(node("src/parse.py")).to_be_visible()
            node("src/config/").click()
            expect(node(binary)).to_be_visible()
            page.mouse.move(500, 300)
            scale = page.locator('[data-action="actual"]')
            initial = scale.inner_text()
            page.mouse.wheel(0, -150)
            expect(scale).not_to_have_text(initial)
            scene = page.locator(".tree-scene")
            transform = lambda: scene.evaluate("s => s.style.transform")
            before = transform()
            stage = page.locator(".tree-stage").bounding_box()
            x, y = stage["x"] + 15, stage["y"] + 20
            page.mouse.move(x, y)
            page.mouse.down()
            page.mouse.move(x + 20, y + 25, steps=4)
            page.mouse.up()
            self.assertNotEqual(transform(), before)
            page.locator('[data-action="fit"]').click()
            expect(scale).to_have_text(initial)
            node("tests/").click()
            page.locator('[data-action="in"]').click()
            page.mouse.move(x, y)
            page.mouse.down()
            page.mouse.move(x+12, y+10, steps=3)
            page.mouse.up()
            node("src/parse.py").hover()
            before = transform()
            node("src/parse.py").click()
            expect(page.locator("#crumb")).to_contain_text("src/parse.py")
            page.reload()
            page.locator("#structure-back").click()
            expect(node("src/parse.py")).to_be_focused()
            expect(node("tests/parse.py")).to_have_count(0)
            self.assertEqual(transform(), before)
            node("src/parse.py").press("ArrowLeft")
            expect(node("src/")).to_be_focused()
            expect(tip.locator(".tip-purpose")).to_have_text(paths["src/"])
            page.keyboard.press("/")
            search = page.locator("#file-filter")
            expect(search).to_be_focused()
            search.fill("parse.py")
            expect(page.locator(".tree-file")).to_have_count(2)
            expect(page.locator(".tree-file").first).to_contain_text("src/parse.py")
            search.fill("missing-file")
            expect(page.locator("#filter-status")).to_contain_text("0")
            search.press("Escape")
            expect(search).to_have_value("")
            page.close()

            touch = browser.new_page(viewport={"width":390,"height":715}, is_mobile=True, has_touch=True, offline=True)
            touch.goto(out.as_uri())
            touch.locator('.map-node[data-path="src/parse.py"]').tap()
            expect(touch.locator("#structure-back")).to_be_visible()
            expect(touch.locator('.map-node[data-name="parse()"]')).to_be_visible()
            expect(touch.locator("#reading")).to_be_hidden()
            touch.locator('.tree-file[data-path="src/parse.py"]').tap()
            expect(touch.locator("#reading")).to_be_visible()
            browser.close()
