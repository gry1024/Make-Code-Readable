"""Resolve teaching outlines and verify that tutorial links land on bundled source."""
import ast
import re

from .file_structure import file_structure


def definition_role(node):
    doc = ast.get_docstring(node)
    if doc:
        first = " ".join(doc.split("\n\n", 1)[0].split())
        return {"zh": first, "en": first}
    if isinstance(node, ast.ClassDef):
        methods = [item.name for item in node.body if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))]
        if methods:
            names = ", ".join(methods)
            return {"zh": "提供方法 " + names + "。", "en": "Provides the methods " + names + "."}
    elif isinstance(node.body[-1], ast.Return) and node.body[-1].value is not None:
        value = ast.unparse(node.body[-1].value)
        if len(value) <= 130:
            return {"zh": "末尾返回 " + value + "。", "en": "Its final return expression is " + value + "."}
    if all(isinstance(part, ast.Pass) for part in node.body):
        return {"zh": "定义了占位接口，当前实现只有 pass。", "en": "Declares a placeholder whose body contains only pass."}
    calls = []
    for part in node.body:
        if isinstance(part, ast.Expr) and isinstance(part.value, ast.Call):
            name = ast.unparse(part.value.func)
            if len(name) <= 70 and name not in calls:
                calls.append(name)
    if calls:
        names = ", ".join(calls[:3])
        return {"zh": "在执行过程中调用 " + names + "。", "en": "Calls " + names + " in its body."}
    return {}


def python_outline(file, tree=None):
    if tree is None:
        try:
            tree = ast.parse(file["code"])
        except (ValueError, SyntaxError, RecursionError):
            return []
    symbols = []
    definitions = (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)

    def visit(body, prefix=""):
        for node in body:
            if not isinstance(node, definitions):
                continue
            name = prefix + node.name
            symbol = {"name": name, "start": node.lineno, "end": node.end_lineno}
            symbol["kind"] = "class" if isinstance(node, ast.ClassDef) else ("method" if prefix else "function")
            role = definition_role(node)
            # Old annotations may already describe this definition in its own block.
            block = next((b for b in file["blocks"] if b["start"] == node.lineno), {})
            for lang in ("zh", "en"):
                symbol[lang] = block.get("summary_" + lang) or role.get(lang, "")
            symbols.append(symbol)
            if isinstance(node, ast.ClassDef):
                visit(node.body, name + ".")

    visit(tree.body)
    return symbols


def bilingual(value, where):
    if not isinstance(value, dict) or any(
        not isinstance(value.get(k), str) or not value[k].strip() for k in ("zh", "en")
    ):
        raise ValueError(f"{where}: expected nonempty zh and en text")


def check_range(target, length, where):
    start, end = target.get("start"), target.get("end")
    if type(start) is not int or type(end) is not int or not 1 <= start <= end <= length:
        raise ValueError(f"{where}: invalid source range {start}-{end} (length {length})")


# For a direct build, recognize explicit declarations in common brace-based languages.
# Ignore quoted text and comments while finding names; keep original lines for source evidence.
_MASK = re.compile(r"""//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`""")
_DECL = re.compile(r"^\s*(?:(?:export|default|declare|abstract|pub(?:\([^)]*\))?|async|unsafe)\s+)*"
                   r"(?P<type>class|interface|enum|struct|trait|function|func|fn)\s*\*?\s+"
                   r"(?P<name>[A-Za-z_$][\w$]*)\b")
_ARROW = re.compile(r"^\s*(?:export\s+)?(?:const|let)\s+([\w$]+)\s*=\s*(?:async\s+)?"
                    r"(?:\([^)]*\)|[\w$]+)\s*(?::[^=]+)?=>")
_METHOD = re.compile(r"^\s*(?:(?:public|private|protected|readonly|static|async|override|get|set)\s+)*"
                     r"(#?[\w$]+)\s*\([^)]*\)\s*(?::[^{]+)?\s*\{")
_JS_LANGS = {"javascript", "typescript"}


def declaration_outline(file):
    language = file["language"]
    if language not in _JS_LANGS | {"go", "rust"}:
        return []
    raw = file["code"].splitlines()
    masked = _MASK.sub(lambda m: re.sub(r"[^\n]", " ", m[0]), file["code"])
    symbols, classes = [], {}
    depth = 0
    for number, line in enumerate(masked.splitlines(), 1):
        match = _DECL.match(line)
        name = kind = None
        if match:
            name = match["name"]
            kind = "function" if match["type"] in {"function", "func", "fn"} else "class"
            if language in _JS_LANGS and match["type"] == "class" and "{" in line:
                classes[depth + 1] = name
        elif language in _JS_LANGS:
            arrow = _ARROW.match(line)
            method = _METHOD.match(line) if depth in classes else None
            if arrow:
                name, kind = arrow[1], "function"
            elif method:
                name, kind = classes[depth] + "." + method[1], "method"
        depth += line.count("{") - line.count("}")
        classes = {level: owner for level, owner in classes.items() if level <= depth}
        if not name:
            continue
        previous = raw[number - 2].strip() if number > 1 else ""
        comment = previous.removeprefix("//").strip() if previous.startswith("//") else ""
        if previous.endswith("*/"):
            doc = []
            for index in range(number - 2, -1, -1):
                entry = raw[index].strip()
                if not entry.startswith(("*", "/**")):
                    break
                part = entry.removeprefix("/**").removesuffix("*/").lstrip("*").strip()
                if part and not part.startswith("@"):
                    doc.append(part)
                if entry.startswith("/**"):
                    break
            comment = " ".join(reversed(doc))
        statement = raw[number - 1].strip()
        tail = re.search(r"\breturn\b([^;{}]+)(?:;|\s*}\s*$)", line) if kind != "class" else None
        result = raw[number - 1][tail.start(1):tail.end(1)].strip() if tail else ""
        if comment:
            zh = en = comment
        elif result:
            zh, en = "返回 " + result + "。", "Returns " + result + "."
        else:
            excerpt = statement[:160]
            zh, en = "源码声明：" + excerpt, "Declaration: " + excerpt
        symbols.append(dict(name=name, kind=kind, start=number, end=number, zh=zh, en=en))
    return symbols


def symbol_kind(symbol, lines):
    """Classify an existing source anchor without treating dotted resource names as methods."""
    line = lines[symbol["start"] - 1].strip()
    if re.match(r"(?:resource|data|variable|output|module|provider)\s+[\x22\x27]", line):
        return "declaration"
    if re.search(r"\b(?:class|interface|struct|enum|trait)\s+[\w$]+", line):
        return "class"
    if re.search(r"\b(?:function|func|fn|def|fun)\s+|\([^)]*\)\s*=>", line):
        return "method" if "." in symbol["name"] else "function"
    if re.match(r"(?:(?:public|private|protected|static|async|override|final)\s+)*[\w$]+\s*\(", line):
        return "method" if "." in symbol["name"] else "function"
    return "declaration"


def prepare_guides(files, structure):
    lengths = {f["path"]: len(f["code"].splitlines()) for f in files}
    for file in files:
        path = file["path"]
        parsed = None
        if file["language"] == "python":
            try:
                parsed = ast.parse(file["code"])
            except (ValueError, SyntaxError, RecursionError):
                pass
            outline = python_outline(file, parsed) if parsed else []
        elif file.get("symbols"):
            outline = []
        else:
            outline = declaration_outline(file)
        by_start = {s["start"]: s for s in outline}
        source_lines = file["code"].splitlines()
        for symbol in file.get("symbols", []):
            bilingual(symbol, path)
            check_range(symbol, lengths[path], path)
            if not isinstance(symbol.get("name"), str) or not symbol["name"].strip():
                raise ValueError(f"{path}: symbol needs a name")
            inferred = by_start.get(symbol["start"], {})
            kind = symbol.get("kind") or inferred.get("kind") or symbol_kind(symbol, source_lines)
            by_start[symbol["start"]] = {**symbol, "kind": kind}
        file["symbols"] = [by_start[n] for n in sorted(by_start)]
        file["outline"] = file_structure(file, parsed)

    chapters = structure.get("chapters", [])
    ids = set()
    for chapter in chapters:
        key = chapter.get("id")
        if not isinstance(key, str) or not key.strip() or key in ids:
            raise ValueError(f"invalid or duplicate chapter id: {key}")
        ids.add(key)
        for field in ("title", "body"):
            bilingual(chapter.get(field), f"{key}.{field}")
        if not chapter.get("refs"):
            raise ValueError(f"{key}: chapter needs a source reference")
        for ref in chapter["refs"]:
            path = ref.get("file")
            if path not in lengths:
                raise ValueError(f"{key}: unknown source file {path}")
            check_range(ref, lengths[path], f"{key}: {path}")
            bilingual(ref, f"{key}: {path}")
    for edge in structure.get("edges", []):
        if edge.get("from") not in ids or edge.get("to") not in ids:
            raise ValueError(f"unknown chapter in edge: {edge}")
        bilingual(edge, "edge")
