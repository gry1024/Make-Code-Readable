"""List source operations to inspect for missing reading notes.

Run after mcr.schema. This editorial report never generates annotations.
"""
import argparse
import ast
import json
import re
from bisect import bisect_left
from collections import Counter
from pathlib import Path


def python_operations(source):
    tree = ast.parse(source)
    guard = ast.dump(ast.parse("__name__ == '__main__'", mode="eval").body)
    launch = ast.dump(ast.parse("main()").body[0])
    skipped = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.If) and ast.dump(node.test) == guard:
            skipped.add(node)
            skipped.update(child for child in node.body
                           if isinstance(child, ast.Expr) and ast.dump(child) == launch)
    for node in ast.walk(tree):
        if node in skipped or not isinstance(node, (ast.stmt, ast.ExceptHandler)):
            continue
        if isinstance(node, (ast.Import, ast.ImportFrom, ast.ClassDef, ast.FunctionDef,
                             ast.AsyncFunctionDef, ast.Pass, ast.Global, ast.Nonlocal)):
            continue
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            continue
        yield node.lineno


def operation_lines(path, source):
    if path.suffix.lower() == ".py":
        try:
            return sorted(set(python_operations(source)))
        except SyntaxError:
            pass  # Older host interpreters may not parse the target's Python version.
    # A lexical checklist for other languages; the author interprets the result.
    return [n for n, line in enumerate(source.splitlines(), 1)
            if line.strip() and not line.lstrip().startswith(("#", "//"))
            and any(char.isalnum() for char in line)]


def review_file(path, blocks):
    source = path.read_text(encoding="utf-8-sig", errors="replace")
    return coverage_findings(source.splitlines(), operation_lines(path, source), blocks)


def coverage_findings(lines, operations, blocks):
    notes = [note for block in blocks for note in block["lines"]]
    covered = {n for note in notes for n in range(note["n"], note.get("end", note["n"]) + 1)}
    missing = [(n, lines[n - 1].strip()) for n in operations if n not in covered]

    # A single range across a whole file can cover all line numbers while
    # leaving independent paragraphs without their own explanations.
    paragraphs = []
    for n in operations:
        if not paragraphs or any(not line.strip() for line in lines[paragraphs[-1][-1]:n - 1]):
            paragraphs.append([])
        paragraphs[-1].append(n)
    note_starts = sorted(note["n"] for note in notes)
    continuations = []
    for paragraph in paragraphs:
        first, last = paragraph[0], paragraph[-1]
        next_start = bisect_left(note_starts, first)
        if first not in covered or (next_start < len(note_starts) and note_starts[next_start] <= last):
            continue
        # An annotation immediately before the first statement can explain it
        # (e.g. a note anchored to the function signature or control header).
        previous_op = bisect_left(operations, first) - 1
        if previous_op >= 0 and operations[previous_op] >= note_starts[next_start - 1]:
            continuations.append((first, last))
    return missing, continuations


def detail_findings(operations, blocks):
    """Flag repeated captions and unusually terse multi-operation passages for editorial review."""
    notes = [note for block in blocks for note in block["lines"]]
    normalized = {lang: [" ".join(n[lang].casefold().split()) for n in notes] for lang in ("zh", "en")}
    counts = {lang: Counter(values) for lang, values in normalized.items()}
    for i, note in enumerate(notes):
        first, last = note["n"], note.get("end", note["n"])
        repeated = [lang for lang in counts if counts[lang][normalized[lang][i]] > 1]
        if repeated:
            yield first, last, "identical explanation at another source location (" + ", ".join(repeated) + ")"
        hits = bisect_left(operations, last + 1) - bisect_left(operations, first)
        if hits < 2:
            continue
        # A screening signal, not a minimum length for a good note. Check either translation.
        zh = re.findall(r"[\u3400-\u9fff]|[\w]+", note["zh"], flags=re.ASCII)
        en = re.findall(r"\b[\w'-]+\b", note["en"])
        terse = [lang for lang, short in (("zh", len(zh) <= 16), ("en", len(en) <= 7)) if short]
        if terse:
            yield first, last, f"brief caption across {hits} operations ({', '.join(terse)}): check mechanism and consequence"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    parser.add_argument("--annotations", type=Path)
    args = parser.parse_args()
    directory = args.annotations or args.repo / ".mcr" / "annotations"
    manifest = args.repo / ".mcr" / "manifest.json"
    annotations = {}
    for path in sorted(directory.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        annotations[data["file"]] = data["blocks"]
    files = set(annotations)
    if manifest.exists():
        plan = json.loads(manifest.read_text(encoding="utf-8"))
        files.update(item["path"] for batch in plan["batches"] for item in batch["files"])
    if not files:
        parser.error("no manifest entries or annotation files found")
    total = 0
    continued = 0
    detail = 0
    for name in sorted(files):
        path = args.repo / name
        source = path.read_text(encoding="utf-8-sig", errors="replace")
        operations = operation_lines(path, source)
        blocks = annotations.get(name, [])
        missing, continuations = coverage_findings(source.splitlines(), operations, blocks)
        findings = list(detail_findings(operations, blocks))
        if missing or continuations or findings:
            print(name)
            for n, code in missing:
                print(f"  L{n}: {code}")
            for first, last in continuations:
                print(f"  L{first}-L{last}: covered only by a note from an earlier paragraph")
            for first, last, reason in findings:
                print(f"  L{first}-L{last}: {reason}")
            total += len(missing)
            continued += len(continuations)
            detail += len(findings)
    print(f"{len(files)} files reviewed; {total} uncovered operation starts, {continued} paragraphs to inspect for grouping.")
    print(f"{detail} notes to inspect for explanatory detail.")


if __name__ == "__main__":
    main()
