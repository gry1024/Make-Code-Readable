"""List source operations to inspect for missing reading notes.

Run after mcr.schema. This editorial report never generates annotations.
"""
import argparse
import ast
import json
from bisect import bisect_left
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
    notes = [note for block in blocks for note in block["lines"]]
    covered = {n for note in notes for n in range(note["n"], note.get("end", note["n"]) + 1)}
    lines = source.splitlines()
    operations = operation_lines(path, source)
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
    for name in sorted(files):
        missing, continuations = review_file(args.repo / name, annotations.get(name, []))
        if missing or continuations:
            print(name)
            for n, code in missing:
                print(f"  L{n}: {code}")
            for first, last in continuations:
                print(f"  L{first}-L{last}: covered only by a note from an earlier paragraph")
            total += len(missing)
            continued += len(continuations)
    print(f"{len(files)} files reviewed; {total} uncovered operation starts, {continued} paragraphs to inspect for grouping.")


if __name__ == "__main__":
    main()
