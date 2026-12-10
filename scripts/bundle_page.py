"""Bundle app/ into one self-contained HTML file: dist/index.html.

The page in app/ loads picker.js, data.js, validation.js and picks.js as ES modules.
Some viewers (the Claude iPhone app) do not load an artifact's separate script files,
so the published page inlines all of them into one classic <script>.

Usage: python3 scripts/bundle_page.py
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "app"
html = (APP / "index.html").read_text(encoding="utf-8")

m = re.search(r'<script type="module">\n(.*?)</script>', html, re.S)
assert m, "module script not found"
main = re.sub(r'^import .*?;\n', "", m.group(1), flags=re.M)

def module(name, var=None):
    src = (APP / name).read_text(encoding="utf-8")
    src = re.sub(r"^export (const|function|let)", r"\1", src, flags=re.M)
    if var:
        src = src.replace("export default ", f"const {var} = ", 1)
    assert "export " not in src and "import " not in src, name
    return f"// ---- {name} ----\n{src}\n"

bundle = ("(function () {\n" + module("picker.js") + module("data.js", "data") + module("validation.js", "val")
          + module("picks.js", "picks") + "// ---- page ----\n" + main + "})();\n")
out_html = html[:m.start()] + "<script>\n" + bundle + "</script>" + html[m.end():]
out = ROOT / "dist/index.html"
out.parent.mkdir(exist_ok=True)
out.write_text(out_html, encoding="utf-8")
print(f"wrote {out.relative_to(ROOT)} ({len(out_html.encode()) // 1024} KB)")
