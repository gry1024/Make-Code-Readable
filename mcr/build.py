"""Build a self-contained reader.html from a repo + MCR annotations.

Usage: python -m mcr.build <repo_path> --annotations <dir> --out reader.html
"""

import argparse
import base64
import datetime
import json
import os
import sys
from uuid import uuid4
from html import escape
from pathlib import Path

from .architecture import describe_tree, repository_map
from .schema import validate_file
from .book import load_book
from .scan import repository_entries
from .tutorial import prepare_guides

VIEWER_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "viewer")

LANG_BY_EXT = {
    ".py": "python", ".js": "javascript", ".jsx": "javascript", ".mjs": "javascript",
    ".ts": "typescript", ".tsx": "typescript", ".go": "go", ".rs": "rust",
    ".java": "java", ".c": "c", ".h": "c", ".cpp": "cpp", ".cc": "cpp", ".hpp": "cpp",
    ".cs": "csharp", ".rb": "ruby", ".php": "php", ".swift": "swift", ".kt": "kotlin",
    ".sh": "bash", ".bash": "bash", ".zsh": "bash", ".json": "json", ".yaml": "yaml",
    ".yml": "yaml", ".toml": "ini", ".ini": "ini", ".md": "markdown", ".html": "xml",
    ".xml": "xml", ".css": "css", ".scss": "scss", ".sql": "sql", ".lua": "lua",
    ".vue": "xml", ".svelte": "xml", ".r": "r", ".scala": "scala", ".pl": "perl",
    ".dockerfile": "dockerfile",
}


def read_text(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


def load_payload(repo_path: str, ann_dir: str, output=None):
    repo_path = os.path.abspath(repo_path)
    files = []
    errors = []
    default_annotations = Path(repo_path) / ".mcr" / "annotations"
    directory = Path(ann_dir) if ann_dir else default_annotations
    names = [] if directory.resolve() == default_annotations.resolve() and not directory.exists() else os.listdir(directory)
    for name in sorted(names):
        if not name.endswith(".json"):
            continue
        ann_path = os.path.join(directory, name)
        errors.extend(validate_file(ann_path, repo_path))
        with open(ann_path, encoding="utf-8") as f:
            ann = json.load(f)
        rel = ann.get("file", "")
        src = os.path.join(repo_path, rel)
        if not os.path.isfile(src):
            continue
        code = read_text(src)
        if ann.get("language") in (None, "", "auto"):
            ann["language"] = LANG_BY_EXT.get(os.path.splitext(rel)[1].lower(), "plaintext")
        files.append({
            "path": rel,
            "language": ann["language"],
            "note_zh": ann.get("note_zh", ""),
            "note_en": ann.get("note_en", ""),
            "code": code,
            "symbols": ann.get("symbols", []),
            "blocks": ann["blocks"],
        })
    if errors:
        for e in errors:
            print("ERROR:", e, file=sys.stderr)
        print("annotation validation failed; fix errors or run mcr.schema for details", file=sys.stderr)
        sys.exit(1)

    # Keep paths for resources as well as code. Bundle small unannotated text as plain source.
    annotated = {f["path"] for f in files}
    tree = []
    for rel, full, readable in repository_entries(repo_path, [output] if output else []):
        tree.append(rel)
        if readable and rel not in annotated and os.path.getsize(full) <= 200_000:
            with open(full, encoding="utf-8", errors="replace") as fh:
                files.append({
                    "path": rel, "language": LANG_BY_EXT.get(os.path.splitext(rel)[1].lower(), "plaintext"),
                    "note_zh": "", "note_en": "", "code": fh.read(), "blocks": [],
                })
    structure = {}
    structure_path = os.path.join(repo_path, ".mcr", "structure.json")
    if os.path.isfile(structure_path):
        with open(structure_path, encoding="utf-8") as f:
            structure = json.load(f)

    book = load_book(repo_path, files)
    if book:
        # A native book supersedes the legacy chapter cards and their old anchors.
        structure = {k:v for k,v in structure.items() if k not in ("chapters", "edges")}
    prepare_guides(files, structure)
    files.sort(key=lambda f: f["path"])
    return {
        "repo": os.path.basename(repo_path.rstrip(os.sep)) or repo_path,
        "generated": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "files": files,
        "book": book,
        "tree": sorted(tree),
        "architecture": repository_map(repo_path, tree, files, structure),
        "structure": structure,
    }


def render(payload: dict) -> str:
    if "architecture" in payload and "paths" not in payload["architecture"]:
        tree = payload.get("tree") or [f["path"] for f in payload["files"]]
        summary, notes = describe_tree(tree, payload["files"], payload.get("structure", {}), payload["architecture"])
        payload = dict(payload, architecture=dict(payload["architecture"], summary=summary, paths=notes))
    elif "architecture" not in payload:
        payload = dict(payload, architecture=repository_map(".", payload.get("tree", []),
                       payload["files"], payload.get("structure", {}), authored=payload.get("architecture", {})))
    template = read_text(os.path.join(VIEWER_DIR, "template.html")).replace("__MCR_TITLE__", escape(payload["repo"]))
    css = read_text(os.path.join(VIEWER_DIR, "style.css"))
    with open(os.path.join(VIEWER_DIR, "vendor", "seti.woff"), "rb") as font:
        css = css.replace("__MCR_SETI__", base64.b64encode(font.read()).decode("ascii"))
    css += "\n/* Seti UI font\n" + read_text(os.path.join(VIEWER_DIR, "vendor", "seti-LICENSE.txt")) + "*/"
    js = read_text(os.path.join(VIEWER_DIR, "app.js"))
    js = js.replace("/*__MCR_GUIDE__*/", read_text(os.path.join(VIEWER_DIR, "guide.js")))
    js = js.replace("/*__MCR_ARCHITECTURE__*/", read_text(os.path.join(VIEWER_DIR, "architecture.js")))
    js = js.replace("/*__MCR_BOOK__*/", read_text(os.path.join(VIEWER_DIR, "book.js")))
    hljs = read_text(os.path.join(VIEWER_DIR, "vendor", "highlight.min.js"))
    data = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    book_scripts = ""
    libraries = ["markdown-it", "mermaid"] if payload.get("book") else []
    for name in libraries:
        vendor = os.path.join(VIEWER_DIR, "vendor")
        notice = read_text(os.path.join(vendor, name + "-LICENSE.txt"))
        library = read_text(os.path.join(vendor, name + ".min.js"))
        book_scripts += "<script>/*" + notice + "*/\n" + library.replace("</script", "<\\/script") + "</script>\n"
    html = template.replace("<!--__MCR_BOOK_SCRIPTS__-->", book_scripts)
    html = html.replace("/*__MCR_CSS__*/", css)
    html = html.replace("/*__MCR_HLJS__*/", hljs)
    html = html.replace("/*__MCR_APP__*/", js)
    html = html.replace('"__MCR_DATA__"', data)
    return html


def build(repo_path: str, ann_dir: str, out: str) -> str:
    payload = load_payload(repo_path, ann_dir, out)
    html = render(payload)
    destination = Path(out).resolve()
    temporary = destination.with_name(f".mcr-{uuid4().hex}.tmp")
    try:
        with temporary.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(html)
        if destination.exists():
            temporary.chmod(destination.stat().st_mode & 0o777)
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)
    return out


def main(argv=None):
    p = argparse.ArgumentParser(prog="mcr.build", description=__doc__)
    p.add_argument("repo", help="path to the source repository")
    p.add_argument("--annotations", help="annotation directory (defaults to <repo>/.mcr/annotations)")
    p.add_argument("--out", default="reader.html", help="output HTML path (default: reader.html)")
    args = p.parse_args(argv)
    out = build(args.repo, args.annotations, args.out)
    size = os.path.getsize(out)
    print(f"built {out} ({size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
