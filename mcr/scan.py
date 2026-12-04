"""Scan a repo and split annotatable source files into ordered batches.

Creates <repo>/.mcr/manifest.json used by the MCR skill to annotate large
repositories incrementally and resumably.

Usage:
    python3 -m mcr.scan <repo> [--batch-files 5] [--batch-lines 1200]
    python3 -m mcr.scan <repo> --next     # print the next pending batch
"""

import argparse
import codecs
import json
import os
import subprocess
import sys

SKIP_DIRS = {
    ".git", ".mcr", "node_modules", "dist", "build", "target", "vendor",
    ".venv", "venv", "__pycache__", ".next", ".nuxt", "coverage", ".idea",
    ".vscode", "out", "bin", "obj", ".tox", ".pytest_cache", ".cache",
}
SKIP_FILES = {
    "package-lock.json", "pnpm-lock.yaml", "yarn.lock", "cargo.lock",
    "poetry.lock", "composer.lock", "gemfile.lock", "uv.lock",
}
ASSET_EXT = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".pdf", ".mp3", ".mp4",
    ".zip", ".gz", ".xz", ".7z", ".docx", ".pptx", ".xlsx", ".woff", ".woff2",
    ".npy", ".npz", ".pt", ".pth", ".safetensors", ".parquet", ".sqlite", ".bin",
}
SOURCE_EXT = {
    ".py", ".js", ".jsx", ".mjs", ".ts", ".tsx", ".go", ".rs", ".java",
    ".c", ".h", ".cpp", ".cc", ".hpp", ".cs", ".rb", ".php", ".swift",
    ".kt", ".sh", ".bash", ".zsh", ".json", ".yaml", ".yml", ".toml",
    ".md", ".html", ".xml", ".css", ".scss", ".sql", ".lua", ".vue",
    ".svelte", ".r", ".scala",
}
ENTRY_NAMES = {
    "main", "index", "app", "cli", "server", "mod", "lib", "__main__",
}
MAX_LINES = 2000


def is_source_file(name: str, sample=None) -> bool:
    lower = name.lower()
    if (lower in SKIP_FILES or lower == ".env" or lower.startswith(".env.")
            or lower.endswith((".min.js", ".min.css", ".pb.go", ".pem", ".key"))
            or lower in {"id_rsa", "id_ed25519", ".npmrc", ".netrc", ".pypirc"}):
        return False
    if lower == "dockerfile" or lower == "makefile":
        return True
    if os.path.splitext(lower)[1] in SOURCE_EXT:
        return True
    if sample is None:
        return False
    # Unknown languages and declarative files remain readable as plain text.
    try:
        codecs.getincrementaldecoder("utf-8-sig")().decode(sample, final=False)
    except UnicodeDecodeError:
        return False
    return True


def repository_entries(repo, exclude=()):
    """Yield repository-relative paths and whether to include their text as source."""
    repo = os.path.abspath(repo)
    excluded = {os.path.abspath(path) for path in exclude}
    ignored = (SKIP_DIRS - {"bin"}) | {".hg", ".svn", ".terraform", ".mypy_cache", ".ruff_cache", ".work"}
    names = None
    if os.path.exists(os.path.join(repo, ".git")):
        try:
            args = ["git", "-C", repo, "ls-files", "-coz", "--exclude-standard"]
            args.extend("--exclude=" + name + "/" for name in sorted(ignored))
            listing = subprocess.run(args,
                                     capture_output=True, check=True)
            names = (os.fsdecode(name) for name in listing.stdout.split(b"\0") if name)
        except (OSError, subprocess.CalledProcessError):
            pass
    if names is None:
        def walk():
            for directory, dirs, files in os.walk(repo):
                dirs[:] = sorted(d for d in dirs if d not in ignored)
                for name in sorted(files):
                    yield os.path.relpath(os.path.join(directory, name), repo).replace(os.sep, "/")
        names = walk()
    for rel in names:
        full = os.path.join(repo, rel)
        if rel.startswith(".mcr/") or os.path.abspath(full) in excluded or not os.path.isfile(full):
            continue
        if os.path.islink(full) or os.path.splitext(rel)[1].lower() in ASSET_EXT:
            yield rel, full, False
            continue
        try:
            with open(full, "rb") as stream:
                sample = stream.read(4096)
        except OSError:
            continue
        if rel.lower().endswith(".html") and b"Make Code Readable</title>" in sample and b"--code-font-size" in sample:
            continue
        text = not any(byte < 9 or 13 < byte < 32 for byte in sample)
        yield rel, full, text and is_source_file(os.path.basename(rel), sample)


def count_lines(path: str) -> int:
    try:
        with open(path, "rb") as f:
            data = f.read()
        if b"\x00" in data[:4096]:
            return -1
        return data.count(b"\n") + (0 if not data or data.endswith(b"\n") else 1)
    except OSError:
        return -1


def priority(rel: str, readme_text: str) -> int:
    stem = os.path.splitext(os.path.basename(rel))[0].lower()
    score = 0
    if stem in ENTRY_NAMES:
        score += 40
    if readme_text and rel in readme_text:
        score += 25
    score -= rel.count("/")
    return score


def scan(repo: str, batch_files: int, batch_lines: int):
    repo = os.path.abspath(repo)
    readme_text = ""
    for name in ("README.md", "README.rst", "README.txt", "readme.md"):
        p = os.path.join(repo, name)
        if os.path.isfile(p):
            with open(p, encoding="utf-8", errors="replace") as f:
                readme_text = f.read()
            break

    entries, oversized = [], []
    for rel, full, readable in repository_entries(repo):
        if not readable:
            continue
        n = count_lines(full)
        if n < 0:
            continue
        if n > MAX_LINES:
            oversized.append({"path": rel, "lines": n})
            continue
        entries.append({"path": rel, "lines": n, "priority": priority(rel, readme_text),
                        "status": "pending"})

    entries.sort(key=lambda e: (-e["priority"], e["lines"], e["path"]))
    batches, cur, cur_lines = [], [], 0
    for e in entries:
        if cur and (len(cur) >= batch_files or cur_lines + e["lines"] > batch_lines):
            batches.append(cur)
            cur, cur_lines = [], 0
        cur.append(e)
        cur_lines += e["lines"]
    if cur:
        batches.append(cur)

    return {
        "repo": os.path.basename(repo) or repo,
        "batch_files": batch_files,
        "batch_lines": batch_lines,
        "batches": [{"id": i + 1, "files": b} for i, b in enumerate(batches)],
        "oversized_skipped": oversized,
    }


def main(argv=None):
    p = argparse.ArgumentParser(prog="mcr.scan", description=__doc__)
    p.add_argument("repo")
    p.add_argument("--batch-files", type=int, default=5)
    p.add_argument("--batch-lines", type=int, default=1200)
    p.add_argument("--next", action="store_true", help="print the next pending batch and exit")
    args = p.parse_args(argv)

    mcr_dir = os.path.join(args.repo, ".mcr")
    manifest_path = os.path.join(mcr_dir, "manifest.json")

    if args.next:
        with open(manifest_path, encoding="utf-8") as f:
            manifest = json.load(f)
        for b in manifest["batches"]:
            pending = [e for e in b["files"] if e["status"] == "pending"]
            if pending:
                print(f"batch {b['id']}:")
                for e in pending:
                    print(f"  {e['path']} ({e['lines']} lines)")
                return
        print("all batches done")
        return

    manifest = scan(args.repo, args.batch_files, args.batch_lines)
    os.makedirs(os.path.join(mcr_dir, "annotations"), exist_ok=True)
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    total = sum(len(b["files"]) for b in manifest["batches"])
    print(f"{total} source files → {len(manifest['batches'])} batches (manifest: {manifest_path})")
    for b in manifest["batches"]:
        lines = sum(e["lines"] for e in b["files"])
        print(f"  batch {b['id']}: {len(b['files'])} files, {lines} lines")
        for e in b["files"]:
            print(f"    {e['path']} ({e['lines']})")
    if manifest["oversized_skipped"]:
        print(f"skipped {len(manifest['oversized_skipped'])} oversized files (> {MAX_LINES} lines):")
        for e in manifest["oversized_skipped"]:
            print(f"    {e['path']} ({e['lines']})")


if __name__ == "__main__":
    sys.exit(main())
