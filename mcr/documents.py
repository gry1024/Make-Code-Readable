"""Prepare offline assets and delimited records for document previews."""
import base64
import csv
import io
import posixpath
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

MARKDOWN = {".md", ".mdown", ".markdown"}
TABLES = {".csv", ".tsv", ".tab"}
IMAGE_TYPES = {".png": "png", ".jpg": "jpeg", ".jpeg": "jpeg", ".gif": "gif",
               ".webp": "webp", ".svg": "svg+xml"}
# Inline and reference-style Markdown image sources, including angle-bracket paths.
DESTINATION = re.compile(r"(?:!\[[^\n]*?\]\(\s*|^ {0,3}\[[^\]\n]+\]:\s*)(?:<([^>\n]+)>|((?:[^\s()]|\([^()\n]*\))+))", re.M)


def parse_table(source, suffix):
    delimiter = "\t" if suffix != ".csv" else ","
    if suffix == ".csv":
        try:
            delimiter = csv.Sniffer().sniff(source[:8192], delimiters=",;\t").delimiter
        except csv.Error:
            pass
    csv.field_size_limit(max(csv.field_size_limit(), len(source)))
    reader = csv.reader(io.StringIO(source, newline=""), delimiter=delimiter, strict=True)
    rows, ends = [], []
    try:
        for row in reader:
            rows.append(row)
            ends.append(reader.line_num)
    except csv.Error as error:
        return {"error": str(error), "line": reader.line_num}
    return {"rows": rows, "ends": ends}


def prepare_documents(root, paths, files):
    root = Path(root).resolve()
    assets = {}
    inventory = set(paths)
    for file in files:
        suffix = Path(file["path"]).suffix.lower()
        if suffix in TABLES:
            file["table"] = parse_table(file["code"], suffix)
        elif suffix in MARKDOWN:
            for match in DESTINATION.finditer(file["code"]):
                try:
                    url = urlsplit(match[1] or match[2])
                except ValueError:
                    continue
                if url.scheme or url.netloc or not url.path:
                    continue
                path = posixpath.normpath(posixpath.join(posixpath.dirname(file["path"]), unquote(url.path))).lstrip("/")
                mime = IMAGE_TYPES.get(Path(path).suffix.lower())
                if not mime or path not in inventory or path in assets:
                    continue
                src = root / path
                if src.is_symlink() or root not in src.resolve().parents or not src.is_file():
                    continue
                assets[path] = "data:image/" + mime + ";base64," + base64.b64encode(src.read_bytes()).decode("ascii")
    return assets
