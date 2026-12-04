"""Author or deepen source-aligned bilingual notes. Pending prompts belong to the calling agent."""
import argparse
import hashlib
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from .authoring import AwaitingAnswer, responder
from .review_notes import operation_lines
from .scan import scan
from .schema import annotation_filename, validate_file
from .tutorial import prepare_guides


BRIEF = """Write the right-hand reading column for the source below, in Chinese and English.
Read the actual callers, consumers, configuration or tests where they clarify a contract. An earlier
annotation, if supplied, is a draft: preserve its correct facts and expand places that only label an
operation. Divide the implementation at meaningful changes of state, branches and data handoffs.
For each nontrivial passage, explain the mechanism at its actual lines: what arrives, what changes,
why these precise operations matter, and who observes the result. For the important decisions add
a second visible paragraph with a worked value, a contrasting input, a failure/stop condition,
an invariant or a downstream consequence. Pick the evidence that fits the code. In declarative
repositories, identify what interprets the declaration and what changes when its value changes.
Use plain short explanations for simple operations. Leave ordinary delimiters and blank lines empty.
Keep both languages equally specific. Verify a concrete result using the right column alone.

Return a single JSON object. Use file (the exact relative path), language, note_zh, note_en,
symbols (name,kind,start,end,zh,en), and blocks. Include the classes, functions and significant
methods a reader would look for. In declarative files list named resources, configuration or queries.
Use kind class, function, method or declaration. For each definition, give its exact qualified name
and explain its input, result or observable effect here. The same descriptions appear on hover. Each block has start,end,summary_zh,summary_en,lines.
All source lines belong to contiguous nonoverlapping blocks. A lines entry has n, optional end,
zh and en. Put additional paragraphs inside the same string with a blank line. Anchors are inclusive,
one-based and nonoverlapping. No Markdown fence. The filenames and line numbers below are evidence.
"""


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def write_notes(repo):
    repo = Path(repo).resolve()
    meta = repo / ".mcr"
    directory = meta / "annotations"
    directory.mkdir(parents=True, exist_ok=True)
    cache = meta / "pocketflow" / "notes"
    cache.mkdir(parents=True, exist_ok=True)
    manifest = meta / "manifest.json"
    plan = json.loads(manifest.read_text(encoding="utf-8-sig")) if manifest.is_file() else scan(repo, 5, 1200)
    paths = dict.fromkeys(item["path"] for batch in plan["batches"] for item in batch["files"])
    existing = {}
    for document in sorted(directory.glob("*.json")):
        rel = json.loads(document.read_text(encoding="utf-8-sig"))["file"]
        if rel in existing:
            raise ValueError(f"multiple annotations for {rel}")
        existing[rel] = document
        paths.setdefault(rel, None)

    reviewed = 0
    for rel in paths:
        target = (repo / rel).resolve()
        if repo not in target.parents or not target.is_file():
            raise ValueError(f"annotation source missing from repository: {rel}")
        source = target.read_text(encoding="utf-8-sig", errors="replace")
        if not source:
            continue  # An empty source has no valid one-based annotation range.
        reviewed += 1
        document = existing.get(rel, directory / annotation_filename(rel))
        if rel not in existing and document.exists():
            document = directory / (digest(rel) + ".json")
        before = document.read_text(encoding="utf-8-sig") if document.is_file() else ""
        token = digest(BRIEF + "\0" + rel + "\0" + source)
        receipt = cache / (digest(rel) + ".accepted")
        if before and receipt.is_file() and receipt.read_text(encoding="ascii") == token + ":" + digest(before):
            continue
        numbered = "\n".join(f"{n:>5}  {line}" for n, line in enumerate(source.splitlines(), 1))
        prompt = f"{BRIEF}\nRepository: {repo}\nFile: {rel}\n\n{numbered}\n\nExisting draft:\n{before or '(new file)'}"
        candidate = json.loads(responder(cache, "Passage")(prompt))
        if candidate.get("file") != rel:
            raise ValueError(f"expected an annotation for {rel}")
        encoded = json.dumps(candidate, ensure_ascii=False, indent=2) + "\n"
        with NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n", dir=directory, delete=False) as stream:
            stream.write(encoded)
        temp = Path(stream.name)
        try:
            errors = validate_file(str(temp), str(repo))
            if errors:
                raise ValueError("\n".join(errors))
            if not any(block["lines"] for block in candidate["blocks"]) and operation_lines(target, source):
                raise ValueError(f"{rel}: source operations have no bilingual passage notes")
            prepare_guides([dict(candidate, path=rel, code=source, language=candidate.get("language", ""))], {})
            if ((document.read_text(encoding="utf-8-sig") if document.is_file() else "") != before
                    or target.read_text(encoding="utf-8-sig", errors="replace") != source):
                raise ValueError(f"{rel} changed during review; rerun against the current source and notes")
            temp.replace(document)
            receipt.write_text(token + ":" + digest(encoded), encoding="ascii")
        finally:
            temp.unlink(missing_ok=True)
    return reviewed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    try:
        print(f"{write_notes(parser.parse_args().repo.resolve())} files reviewed")
    except AwaitingAnswer as waiting:
        print(waiting)
        raise SystemExit(3)
