"""Bundle PocketFlow's index.md and ordered chapter files without rewriting them."""
import re
from pathlib import Path
from urllib.parse import unquote

from .tutorial import check_range

CONTENTS = re.compile(r"^\s*\d+[.)]\s+\[([^\]]+?)\]\((?:<([^>]+)>|([^\s)]+))\)\s*$", re.M)
LINK = re.compile(r"(?<!!)\[([^\]\n]+)\]\((?:<([^>]+)>|([^\s)]+))\)")
SOURCE = re.compile(r"source:([^#]+)#L(\d+)(?:-L?(\d+))?$")


def prose(markdown):
    """Exclude fenced examples from chapter and source-link validation."""
    lines = []
    fence = ""
    for line in markdown.splitlines():
        stripped = line.lstrip()
        if fence:
            marker = stripped.rstrip()
            if len(marker) >= len(fence) and set(marker) == {fence[0]}:
                fence = ""
        else:
            marker = re.match(r"^(`{3,}|~{3,})", stripped)
            if marker:
                fence = marker[1]
            else:
                lines.append(line)
    return "\n".join(lines)



def load_edition(folder, lengths):
    index = (folder / "index.md").read_text("utf-8-sig")
    chapters = []
    names = set()
    for title, quoted, plain in CONTENTS.findall(prose(index)):
        name = re.sub(r"^\./", "", unquote(quoted or plain))
        if Path(name).name != name or not name.endswith(".md") or name in names or name == "index.md":
            raise ValueError(f"{folder}/index.md: invalid chapter filename {name}")
        names.add(name)
        chapters.append(dict(name=name, title=title.strip(), markdown=(folder / name).read_text("utf-8-sig")))
    if not chapters:
        raise ValueError(f"{folder}/index.md: expected a numbered list of chapter links")
    for page in [dict(name="index.md", markdown=index), *chapters]:
        refs = []
        for label, quoted, plain in LINK.findall(prose(page["markdown"])):
            href = unquote(quoted or plain)
            if href.startswith("source:"):
                m = SOURCE.fullmatch(href)
                if not m or m[1] not in lengths:
                    raise ValueError(f"{page['name']}: unknown source link {href}")
                ref = dict(file=m[1], start=int(m[2]), end=int(m[3] or m[2]), label=label)
                check_range(ref, lengths[m[1]], page["name"])
                refs.append(ref)
            elif ":" not in href and href.split("#")[0].endswith(".md"):
                target = re.sub(r"^\./", "", href.split("#")[0])
                if target not in names and target != "index.md":
                    raise ValueError(f"{page['name']}: missing chapter {target}")
        page["refs"] = refs
    return dict(index=index, chapters=chapters)


def load_book(repo, files):
    root = Path(repo) / ".mcr" / "tutorial"
    if not root.is_dir():
        return None
    lengths = {f["path"]: len(f["code"].splitlines()) for f in files}
    editions = {lang: load_edition(root / lang, lengths) for lang in ("zh", "en")
                if (root / lang / "index.md").is_file()}
    if not editions:
        return None
    if len(editions) == 2:
        zh, en = editions["zh"]["chapters"], editions["en"]["chapters"]
        if len(zh) != len(en):
            raise ValueError("tutorial editions have different chapter counts")
        for i, (original, translated) in enumerate(zip(zh, en), 1):
            def anchors(page):
                return {(r["file"], r["start"], r["end"]) for r in page["refs"]}
            if anchors(original) != anchors(translated):
                raise ValueError(f"chapter {i}: source anchors differ between languages")
    return editions
