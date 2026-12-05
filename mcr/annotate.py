"""Author or deepen source-aligned bilingual notes. Pending prompts belong to the calling agent."""
import argparse
import hashlib
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from .authoring import AwaitingAnswer, responder
from .scan import read_source, scan
from .schema import annotation_filename, read_annotations, source_digest, source_lines, validate_document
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
Explain every nonblank line, including declarations, imports, comments and closing delimiters
(group punctuation with its operation). For code use one explanation per 1–2 nonblank lines.
Core algorithms, state changes, exceptional paths and cross-module calls need concrete effects.
For Markdown, data tables and prose, cover every paragraph or logical group in at most six
nonblank lines. Describe the meaning of fields and values in context. Empty files need a guide
explaining their role and an empty blocks array. Avoid generic repeated captions.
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


WINDOW = 100


def draft_for_window(draft, first, last):
    """Keep usable parts of old drafts, including blocks that only had a heading."""
    selected = []
    blocks = draft.get("blocks")
    for block in blocks if isinstance(blocks, list) else []:
        if not isinstance(block, dict):
            continue
        start, end = block.get("start"), block.get("end")
        if type(start) is not int or type(end) is not int or start > last or first > end:
            continue
        entries = block.get("lines")
        notes = []
        for note in entries if isinstance(entries, list) else []:
            if not isinstance(note, dict):
                continue
            n = note.get("n")
            stop = note.get("end", n)
            if type(n) is int and type(stop) is int and n <= last and first <= stop:
                notes.append(note)
        selected.append(dict(block, lines=notes))
    return selected


def write_notes(repo):
    repo = Path(repo).resolve()
    if not repo.is_dir():
        raise ValueError(f"Source directory does not exist: {repo}")
    meta = repo / ".mcr"
    directory = meta / "annotations"
    cache = meta / "pocketflow" / "notes"
    directory.mkdir(parents=True, exist_ok=True)
    cache.mkdir(parents=True, exist_ok=True)
    # Always discover newly added files; old manifests may have excluded long sources.
    plan = scan(repo, 5, 1200)
    existing = read_annotations(directory)
    paths = [item["path"] for batch in plan["batches"] for item in batch["files"]]
    for rel in paths:
        target = repo / rel
        source = read_source(target)
        fingerprint = source_digest(source)
        lines = source_lines(source)
        document, draft = existing.get(rel, (directory / annotation_filename(rel), {}))
        if not draft and document.exists():
            document = directory / (digest(rel) + ".json")
        if draft.get("source_sha256") == fingerprint and not validate_document(draft, rel, lines):
            continue
        before = document.read_bytes() if document.exists() else None
        result = None
        for offset in range(0, max(1, len(lines)), WINDOW):
            first, last = offset + 1, min(offset + WINDOW, len(lines))
            numbered = "\n".join(f"{i:>5}  {lines[i-1]}" for i in range(first, last + 1))
            block_drafts = draft_for_window(draft, first, last)
            scope = (f"Write only lines {first}–{last} of {len(lines)}, using absolute line numbers."
                     if lines else "This file is empty. Explain its repository role and return blocks: [].")
            prompt = (f"{BRIEF}\nRepository: {repo}\nFile: {rel}\nSource revision: {fingerprint}\n"
                      f"{scope} "
                      "Read adjacent lines from the original file for context. Include the file guide in "
                      "the first window and only symbols whose definition starts in this window.\n"
                      f"{numbered}\nExisting draft for this range:\n" +
                      json.dumps(block_drafts, ensure_ascii=False))
            answer = responder(cache, "Passage")(prompt)
            try:
                part = json.loads(answer)
                problems = validate_document(part, rel, lines, first=first, last=last)
                if problems:
                    raise ValueError("\n".join(problems))
                if result is None:
                    result = dict(part, blocks=[], symbols=[])
                result["blocks"].extend(part["blocks"])
                result["symbols"].extend(part.get("symbols", []))
            except (ValueError, TypeError) as error:
                reply = cache / ("Passage-" + digest(prompt)[:20] + ".answer.md")
                raise ValueError(f"Revise {reply} and rerun:\n{error}") from error
        result["source_sha256"] = fingerprint
        problems = validate_document(result, rel, lines)
        if problems:
            raise ValueError("\n".join(problems))
        prepare_guides([dict(result, path=rel, code=source, language=result.get("language", ""))], {})
        with NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n", dir=directory, delete=False) as stream:
            temp = Path(stream.name)
            stream.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
        try:
            if ((document.read_bytes() if document.exists() else None) != before
                    or read_source(target) != source):
                raise ValueError(f"{rel} changed during review; rerun against the current source and notes")
            temp.replace(document)
        finally:
            temp.unlink(missing_ok=True)
    return len(paths)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    try:
        print(f"{write_notes(parser.parse_args().repo)} files reviewed")
    except AwaitingAnswer as waiting:
        print(waiting)
        raise SystemExit(3)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
