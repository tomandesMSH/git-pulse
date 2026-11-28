"""Guards the hand-written stylesheet that replaced the Tailwind CDN: every class a
template uses must be defined in _utilities.css or in that page's own <style>."""

import re
import unittest
from pathlib import Path

TEMPLATES = Path(__file__).resolve().parent.parent / "git_pulse" / "templates"
UTILITIES = (TEMPLATES / "_utilities.css").read_text(encoding="utf-8")
CLASS_PATTERNS = [
    r'class="([^"{]*)"',            # static markup (skips Jinja expressions)
    r"class:\s*'([^']*)'",          # el(tag, {class: '...'}) in report JS
    r"el\('\w+',\s*'([^']*)'",      # el(tag, 'cls') in app JS
    r"td\([^,]+,\s*'([^']*)'\)",    # td(value, 'cls') helper
]
IGNORED = {"dark"}  # marker class on <html>, intentionally unstyled


def css_selector(cls: str) -> str:
    # Tailwind-style names escape ':', '.', '[' and ']' in selectors: md:x -> .md\:x
    return "." + re.sub(r"[:.\[\]]", lambda m: "\\" + m.group(0), cls)


class TemplateCssTests(unittest.TestCase):
    def test_every_used_class_is_defined(self):
        for page in TEMPLATES.glob("*.html.j2"):
            src = page.read_text(encoding="utf-8")
            own_css = "".join(re.findall(r"<style>(.*?)</style>", src, flags=re.S))
            used = {c for pat in CLASS_PATTERNS for m in re.findall(pat, src) for c in m.split()}
            used |= set(re.findall(r"classList\.\w+\('([\w-]+)'", src))
            missing = sorted(
                c for c in used - IGNORED
                if css_selector(c) not in UTILITIES and not re.search(re.escape(css_selector(c)) + r"(?![\w-])", own_css)
            )
            with self.subTest(page=page.name):
                self.assertEqual(missing, [], f"classes without CSS in {page.name}")

    def test_no_external_stylesheets_or_scripts_except_optional_cdn(self):
        for page in TEMPLATES.glob("*.j2"):
            src = page.read_text(encoding="utf-8")
            external = re.findall(r'(?:src|href)="(https?://[^"]+)"', src)
            allowed = ["https://cdn.jsdelivr.net/npm/chart.js@4.4.4/dist/chart.umd.min.js"]
            with self.subTest(page=page.name):
                self.assertEqual([u for u in external if u not in allowed], [])


if __name__ == "__main__":
    unittest.main()
