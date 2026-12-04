"""Resolve a repository map against real paths, without assuming an execution model."""
from collections import defaultdict
from pathlib import Path
from tempfile import NamedTemporaryFile
import ast
import json
import re

from .authoring import AwaitingAnswer, responder
from .scan import repository_entries
from .tutorial import bilingual, check_range


def tree_children(paths):
    """Map each physical directory (with its trailing slash) to its immediate entries."""
    children = defaultdict(set)
    for path in paths:
        parent = ""
        for name in path.split("/")[:-1]:
            directory = parent + name + "/"
            children[parent].add(directory)
            parent = directory
        children[parent].add(path)
    return children


def entry_description(path, file, children):
    if path in children or not path:
        names = sorted(item[len(path):] for item in children.get(path, ()))
        if not names:
            return {"zh": "仓库中没有可列出的文件。", "en": "The repository has no listed files."}
        sample = ", ".join(names[:4])
        return {"zh": f"包含 {sample} 等 {len(names)} 个直接子项。" if len(names) > 4 else f"包含 {sample}。",
                "en": f"Contains {len(names)} entries, including {sample}." if len(names) > 4 else f"Contains {sample}."}
    name = path.rsplit("/", 1)[-1].lower()
    if name.startswith("readme"):
        return {"zh": "记录此目录或项目的用途和使用说明。", "en": "Documents this project or directory and how to use it."}
    if name.startswith(("license", "licence")):
        return {"zh": "列出使用、复制和分发项目时适用的许可条款。",
                "en": "Sets out the license terms for using, copying and distributing the project."}
    if name == ".gitignore":
        return {"zh": "列出 Git 应忽略的未跟踪路径模式。", "en": "Lists patterns Git ignores for untracked paths."}
    if file is None:
        kind = Path(path).suffix.lstrip(".").upper()
        return {"zh": (kind + " " if kind else "") + "资源文件，保存在 " + (path.rpartition("/")[0] or "仓库根目录") + "。",
                "en": (kind + " " if kind else "") + "resource stored in " + (path.rpartition("/")[0] or "the repository root") + "."}
    code = file["code"].strip()
    if not code:
        return {"zh": "空文件。", "en": "Empty file."}
    if file.get("language") == "python":
        try:
            doc = ast.get_docstring(ast.parse(code))
        except (SyntaxError, ValueError, RecursionError):
            doc = ""
        if doc:
            line = doc.split("\n\n", 1)[0].replace("\n", " ")
            return {"zh": "文件内说明：" + line, "en": line}
    symbols = [s["name"] for s in file.get("symbols", []) if "." not in s["name"]][:4]
    if not symbols:
        symbols = re.findall(r'(?m)^\s*(?:export\s+|pub\s+|public\s+|async\s+|static\s+)*(?:function|class|def|fn|func|interface|struct|resource|variable|output|const|let)\s+["\x27]?([\w$.-]+)', code)[:4]
    if symbols:
        items = ", ".join(symbols)
        return {"zh": "定义了 " + items + "。", "en": "Defines " + items + "."}
    if name.endswith(".json"):
        try:
            value = json.loads(code)
            if isinstance(value, dict) and value:
                keys = ", ".join(str(k) for k in list(value)[:5])
                return {"zh": "保存 JSON 字段 " + keys + "。", "en": "Stores the JSON fields " + keys + "."}
        except (ValueError, RecursionError):
            pass
    excerpt = next((line.strip() for line in code.splitlines() if line.strip() and not line.startswith("#!")), "")[:140]
    return {"zh": "文件内容摘录：" + (excerpt or code[:140]), "en": "File excerpt: " + (excerpt or code[:140])}


def readme_purpose(files):
    readme = next((file for file in files
                   if file["path"].lower() in {"readme.md", "readme.rst", "readme.txt", "readme"}), None)
    if not readme:
        return ""
    for paragraph in re.split(r"\n\s*\n", readme["code"][:6000]):
        lines = [line.strip() for line in paragraph.splitlines() if line.strip()]
        text = " ".join(line for line in lines if not line.startswith(("#", "!", "[!", "<", "=", "-", "\x60\x60\x60")))
        if len(text) > 24 and not re.match(r"https?://|\[.*?\]:", text):
            return text[:360]
    return ""


def describe_tree(paths, files, structure, authored):
    children = tree_children(paths)
    source = {file["path"]: file for file in files}
    written = authored.get("paths", {})
    if not isinstance(written, dict):
        raise ValueError("architecture.paths must map repository paths to bilingual descriptions")
    notes = {}
    for path in sorted(set(paths) | (set(children) - {""})):
        file = source.get(path)
        guide = structure.get("dirs" if path.endswith("/") else "files", {}).get(path.rstrip("/"), {})
        explicit = written.get(path, {})
        if path in written:
            bilingual(explicit, path)
        info = {}
        for lang in ("zh", "en"):
            info[lang] = explicit.get(lang) or (file or {}).get("note_" + lang) or guide.get(lang)
        if not all(info.values()):
            fallback = entry_description(path, file, children)
            info = {lang: info[lang] or fallback[lang] for lang in info}
        notes[path] = info

    summary = authored.get("summary")
    if summary is not None:
        bilingual(summary, "architecture.summary")
    else:
        summary = {lang: structure.get("repo_" + lang) for lang in ("zh", "en")}
        excerpt = readme_purpose(files) if not all(summary.values()) else ""
        fallback = {"zh": "README 摘要：" + excerpt, "en": excerpt} if excerpt else entry_description("", None, children)
        summary = {lang: summary[lang] or fallback[lang] for lang in summary}
    return summary, notes


def repository_map(repo, paths, files, structure, authored=None):
    paths = sorted(set(paths) | {file["path"] for file in files})
    lengths = {file["path"]: len(file["code"].splitlines()) for file in files}
    source = Path(repo) / ".mcr" / "architecture.json"
    if authored is None:
        authored = json.loads(source.read_text(encoding="utf-8-sig")) if source.is_file() else {}
    if not isinstance(authored, dict):
        raise ValueError("architecture.json must contain an object")
    if "modules" in authored and not isinstance(authored["modules"], list):
        raise ValueError("architecture.modules must be a list")
    summary, notes = describe_tree(paths, files, structure, authored)

    # Index actual directory membership once. A directory path ends with '/'.
    members = defaultdict(list)
    for path in paths:
        members[path].append(path)
        prefix = ""
        for name in path.split("/")[:-1]:
            prefix += name + "/"
            members[prefix].append(path)

    modules, ids, covered = [], set(), set()
    for module in authored.get("modules", []):
        if not isinstance(module, dict):
            raise ValueError("architecture module must be an object")
        key = module.get("id")
        if not isinstance(key, str) or not key.strip() or key in ids:
            raise ValueError(f"invalid or duplicate architecture module id: {key}")
        ids.add(key)
        for field in ("title", "role"):
            bilingual(module.get(field), f"{key}.{field}")
        locations = module.get("paths")
        if not isinstance(locations, list) or not locations:
            raise ValueError(f"{key}: expected a list of repository paths")
        owned = set()
        for location in locations:
            if not isinstance(location, str) or location not in members:
                raise ValueError(f"{key}: unknown repository path {location!r}")
            owned.update(members[location])
        refs = module.get("refs", [])
        if not isinstance(refs, list):
            raise ValueError(f"{key}.refs must be a list")
        for ref in refs:
            if not isinstance(ref, dict):
                raise ValueError(f"{key}: expected a source reference object")
            path = ref.get("file")
            if path not in owned or path not in lengths:
                raise ValueError(f"{key}: source reference outside readable module files: {path}")
            check_range(ref, lengths[path], f"{key}: {path}")
            bilingual(ref, f"{key}: {path}")
        modules.append({**module, "files": sorted(owned)})
        covered.update(owned)
    relations = authored.get("relations", [])
    if not isinstance(relations, list):
        raise ValueError("architecture.relations must be a list")
    for edge in relations:
        if not isinstance(edge, dict):
            raise ValueError("architecture relation must be an object")
        if edge.get("from") not in ids or edge.get("to") not in ids:
            raise ValueError(f"unknown module in architecture relation: {edge}")
        bilingual(edge, "architecture relation")

    # Older readers and newly added files still get a complete physical map.
    # Descriptions come from existing file/dir guides. Adjacent paths imply no dependency.
    remaining = [path for path in paths if path not in covered]
    groups = defaultdict(list)
    roots = {path.partition("/")[0] for path in remaining if "/" in path}
    flat_count = sum("/" not in path for path in remaining)
    for path in remaining:
        parts = path.split("/")
        if len(parts) == 1:
            group = "./" if flat_count > 8 else path
        elif len(roots) == 1 and len(parts) > 2:
            group = "/".join(parts[:2]) + "/"
        else:
            group = parts[0] + "/"
        groups[group].append(path)
    file_roles = {file["path"]: {lang: file.get("note_" + lang, "") for lang in ("zh", "en")}
                  for file in files if file.get("note_zh") or file.get("note_en")}
    for location, entries in groups.items():
        key = "path:" + location
        while key in ids:
            key = "path:" + key
        ids.add(key)
        if location.endswith("/"):
            info = structure.get("dirs", {}).get(location.rstrip("/"), {})
        else:
            info = structure.get("files", {}).get(location) or file_roles.get(location, {})
        title = {"zh": location, "en": location}
        if location == "./":
            title = {"zh": "根目录文件", "en": "Root files"}
        modules.append({"id": key, "title": title, "role": info, "paths": [location],
                        "files": entries, "refs": []})
    return {"summary": summary, "paths": notes, "modules": modules, "relations": relations}


def author_map(repo):
    folder = repo / ".mcr"
    dest = folder / "architecture.json"
    data = json.loads(dest.read_text(encoding="utf-8-sig")) if dest.is_file() else {}
    files = sorted({rel for rel, _, _ in repository_entries(repo)})
    keys = set(files) | (set(tree_children(files)) - {""})
    existing = data.get("paths", {})
    if not isinstance(existing, dict):
        raise ValueError("architecture.paths must be an object")
    notes = {key: value for key, value in existing.items() if key in keys}
    for path, note in notes.items():
        bilingual(note, path)
    pending = sorted(keys - notes.keys())
    summary = data.get("summary")
    if summary:
        bilingual(summary, "architecture.summary")
        if not pending and len(notes) == len(existing):
            return dest
    respond = responder(folder / "pocketflow", "Architecture")
    for offset in range(0, max(1, len(pending)), 48):
        batch = pending[offset:offset + 48]
        if not batch and summary:
            break
        prompt = """Read the repository at the given path. This is a left-to-right filesystem tree on a
whiteboard. A reader hovers over one path at a time. Examine each named entry and, as needed,
its callers, imports, configuration, consumers or documentation. Write one or two concrete
sentences in Chinese and English explaining what that particular entry does here. Say what a
file reads, defines, produces or supports. For code, name the principal classes, functions or
methods and say what each contributes. For declarative files name the actual settings or resources. For a directory explain how its contents fit together.
For a binary asset, check usages and neighboring documentation. State only what the evidence
supports. Do not substitute a type label, a filename paraphrase or a list of children for its role.
The root summary explains the repository purpose. Return JSON only, in this format:
{"summary":{"zh":"...","en":"..."},"paths":{"exact/path":{"zh":"...","en":"..."}}}
Include exactly the requested path keys. A directory key ends with /. The tree edges are
automatically derived from the filesystem. Descriptions are plain text; use no Markdown links.
"""
        prompt += "\nRepository: " + str(repo) + "\nPaths in this batch:\n" + json.dumps(batch, ensure_ascii=False)
        response = json.loads(respond(prompt))
        new_notes = response.get("paths")
        if not isinstance(new_notes, dict) or set(new_notes) != set(batch):
            raise ValueError("architecture.paths must contain exactly the requested repository paths")
        for key, note in new_notes.items():
            bilingual(note, key)
        if not summary:
            summary = response.get("summary")
            bilingual(summary, "architecture.summary")
        notes.update(new_notes)

    data.update(summary=summary, paths=notes)
    folder.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=folder, delete=False) as temp:
        temp.write(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    pending_file = Path(temp.name)
    try:
        pending_file.replace(dest)
    finally:
        pending_file.unlink(missing_ok=True)
    return dest

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Prepare a bilingual source-grounded repository architecture map")
    parser.add_argument("repo", type=Path)
    try:
        print(author_map(parser.parse_args().repo.resolve()))
    except AwaitingAnswer as waiting:
        print(waiting)
        raise SystemExit(3)
