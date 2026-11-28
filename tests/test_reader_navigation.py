"""Run with MCR_BROWSER_CHANNEL=msedge or chromium and Playwright installed."""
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
