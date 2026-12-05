"""Validate bilingual annotations against the current repository inventory."""
import hashlib
import json
import sys
from pathlib import Path

from .scan import read_source, repository_entries

DOCUMENT_EXTENSIONS = {".md", ".markdown", ".mdown", ".rst", ".txt", ".csv", ".tsv", ".tab"}


def annotation_filename(rel_path: str) -> str:
    return rel_path.replace("/", "__") + ".json"


def source_digest(source):
    return hashlib.sha256(source.encode("utf-8")).hexdigest()


def source_lines(source):
    lines = source.split("\n")
    if not lines[-1]:
        lines.pop()
    return lines


def bilingual(item, zh, en):
    return all(isinstance(item.get(key), str) and item[key].strip() for key in (zh, en))


def line_ranges(numbers):
    ranges = []
    for n in numbers:
        if ranges and n == ranges[-1][1] + 1:
            ranges[-1][1] = n
        else:
            ranges.append([n, n])
    return ", ".join(f"L{a}" if a == b else f"L{a}–{b}" for a, b in ranges)


def validate_document(ann, rel, lines, *, complete=True, first=1, last=None):
    """Validate inclusive source coordinates, including a single authoring window."""
    last = len(lines) if last is None else last
    errors = []
    if not isinstance(ann, dict) or ann.get("file") != rel:
        return [f"{rel}: expected this exact file path"]
    if complete and first == 1 and not bilingual(ann, "note_zh", "note_en"):
        errors.append(f"{rel}: missing bilingual file guide (note_zh, note_en)")
    blocks = ann.get("blocks")
    if not isinstance(blocks, list):
        return errors + [f"{rel}: blocks must be an array"]
    if not blocks and not any(line.strip() for line in lines[first-1:last]):
        if (first == 1 and last == len(lines)) or first > last:
            return errors
        # Whitespace-only windows in a nonempty file still participate in the block sequence.
        return errors + [f"{rel}: include a block for the blank range L{first}–{last}"]
    cursor = first
    documented = set()
    explanations = {}
    limit = 6 if Path(rel).suffix.lower() in DOCUMENT_EXTENSIONS else 2
    for block in blocks:
        if not isinstance(block, dict):
            return errors + [f"{rel}: invalid block"]
        start, end = block.get("start"), block.get("end")
        if type(start) is not int or type(end) is not int or not first <= start <= end <= last:
            return errors + [f"{rel}: block {start}–{end} beyond file length or requested range L{first}–{last}"]
        if start != cursor:
            errors.append(f"{rel}: expected the next block at L{cursor}, got L{start}")
        cursor = end + 1
        if not bilingual(block, "summary_zh", "summary_en") or not isinstance(block.get("lines"), list):
            return errors + [f"{rel}: L{start}–{end} needs bilingual block summaries and a lines array"]
        for note in block["lines"]:
            if not isinstance(note, dict):
                return errors + [f"{rel}: invalid passage note at L{start}"]
            n = note.get("n")
            stop = note.get("end", n)
            if type(n) is not int or type(stop) is not int or not start <= n <= stop <= end:
                return errors + [f"{rel}: invalid explanation range {n}–{stop} in L{start}–{end}"]
            span = range(n, stop + 1)
            if not documented.isdisjoint(span):
                errors.append(f"{rel}: overlapping explanation at L{n}–{stop}")
            documented.update(span)
            if not bilingual(note, "zh", "en"):
                errors.append(f"{rel}: missing bilingual explanation at L{n}–{stop}")
            elif complete:
                words = tuple(" ".join(note[key].casefold().split()) for key in ("zh", "en"))
                passage = "\n".join(lines[i-1].strip() for i in span).strip()
                if any(w.strip(" .。…") in {"", "todo", "tbd", "待补充", "略", "同上", "same as above"} for w in words):
                    errors.append(f"{rel}: placeholder explanation at L{n}–{stop}")
                if (Path(rel).suffix.lower() not in {".csv", ".tsv", ".tab"} and
                        "\n\n" in passage):
                    errors.append(f"{rel}: split distinct paragraphs at L{n}–{stop}")
                if any(c.isalnum() for c in passage):
                    previous = explanations.setdefault(words, (n, passage))
                    if previous[1] != passage:
                        errors.append(f"{rel}: L{n} repeats the explanation for different source at L{previous[0]}")
            if complete and sum(bool(lines[i-1].strip()) for i in span) > limit:
                errors.append(f"{rel}: L{n}–{stop} needs separate explanations (at most {limit} nonblank lines per note)")
    if cursor != last + 1:
        errors.append(f"{rel}: missing blocks through L{last}, next expected L{cursor}")
    if complete:
        missing = [i for i in range(first, last + 1) if lines[i-1].strip() and i not in documented]
        if missing:
            errors.append(f"{rel}: missing passage explanations at {line_ranges(missing)}")
    return errors


def validate_file(ann_path, repo_path, *, complete=True):
    try:
        ann = json.loads(Path(ann_path).read_text(encoding="utf-8-sig"))
        rel = ann["file"]
        root = Path(repo_path).resolve()
        path = (root / rel).resolve()
        if root not in path.parents:
            return [f"{rel}: outside the repository"]
        source = read_source(path)
        return validate_document(ann, rel, source_lines(source), complete=complete)
    except (OSError, ValueError, KeyError, TypeError) as error:
        return [f"{ann_path}: {error}"]


def read_annotations(directory):
    annotations = {}
    for path in sorted(Path(directory).glob("*.json")):
        try:
            ann = json.loads(path.read_text(encoding="utf-8-sig"))
            rel = ann["file"]
            if not isinstance(rel, str) or not rel or rel in annotations:
                raise ValueError(f"invalid or duplicate file path: {rel}")
        except (ValueError, KeyError, TypeError) as error:
            raise ValueError(f"{path}: {error}") from error
        annotations[rel] = (path, ann)
    return annotations


def checked_files(repo, directory, *, output=None, map_only=False):
    """Return one inventory for validation, the file tree and displayed source."""
    if not Path(repo).is_dir():
        raise ValueError(f"Source directory does not exist: {repo}")
    docs = read_annotations(directory)
    excluded = [path for path, _ in docs.values()]
    if output:
        excluded.append(output)
    files, tree, errors = [], [], []
    for rel, path, readable in repository_entries(repo, excluded):
        tree.append(rel)
        if not readable:
            continue
        source = read_source(path)
        entry = docs.pop(rel, None)
        ann = entry[1] if entry else {"file": rel, "blocks": []}
        if entry:
            errors.extend(validate_document(ann, rel, source_lines(source), complete=not map_only))
            if ann.get("source_sha256") and ann["source_sha256"] != source_digest(source):
                errors.append(f"{rel}: source changed since its annotation was written")
        elif not map_only:
            errors.append(f"{rel}: missing file annotation")
        files.append((rel, source, ann))
    # Retained drafts for deleted files are outside the current inventory.
    if errors:
        raise ValueError("\n".join(errors) + "\nContinue authoring with python -m mcr.annotate <repo>.")
    return tree, files


def main(argv):
    if len(argv) != 3:
        print("Usage: python -m mcr.schema <annotations_dir> <repo>")
        return 2
    try:
        _, files = checked_files(argv[2], argv[1])
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
    print(f"OK: {len(files)} readable files pass bilingual passage coverage")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
