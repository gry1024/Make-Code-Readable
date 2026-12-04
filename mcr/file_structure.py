"""Build a source-backed tree for a single file, independently of repository layout."""
import ast
import json
import re
from pathlib import PurePosixPath


def item(kind, name, start=None, end=None, zh="", en=""):
    result = {"kind": kind, "name": name, "children": []}
    if start:
        result.update(start=start, end=end or start)
    if zh or en:
        result.update(zh=zh, en=en)
    return result


def scoped_statements(body):
    """Walk control flow in source order, stopping at a nested definition."""
    for stmt in body:
        yield stmt
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        for child in ast.iter_child_nodes(stmt):
            if isinstance(child, ast.stmt):
                yield from scoped_statements([child])
            elif isinstance(child, ast.ExceptHandler) or type(child).__name__ == "match_case":
                yield from scoped_statements(child.body)


def assignment_targets(stmt):
    if isinstance(stmt, ast.Assign):
        targets = stmt.targets
    elif isinstance(stmt, (ast.AnnAssign, ast.AugAssign)):
        targets = [stmt.target]
    else:
        return
    def unpack(target):
        if isinstance(target, (ast.Tuple, ast.List)):
            for child in target.elts:
                yield from unpack(child)
        elif isinstance(target, ast.Starred):
            yield from unpack(target.value)
        else:
            yield target
    for target in targets:
        yield from unpack(target)


def is_main_guard(stmt):
    if not isinstance(stmt, ast.If):
        return False
    test = stmt.test
    if not isinstance(test, ast.Compare) or len(test.ops) != 1 or not isinstance(test.ops[0], ast.Eq):
        return False
    pair = (test.left, test.comparators[0])
    return (any(isinstance(n, ast.Name) and n.id == "__name__" for n in pair)
            and any(isinstance(n, ast.Constant) and n.value == "__main__" for n in pair))


def python_structure(file, tree):
    lines = file["code"].splitlines()
    roles = {s["start"]: s for s in file["symbols"]}
    notes = {n["n"]: n for b in file["blocks"] for n in b.get("lines", [])}
    definitions = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)

    def node(kind, name, stmt):
        note = notes.get(stmt.lineno, {})
        if isinstance(stmt, definitions):
            note = roles.get(stmt.lineno, note)
        snippet = lines[stmt.lineno - 1].strip()[:200]
        return item(kind, name, stmt.lineno, stmt.end_lineno,
                    note.get("zh") or snippet, note.get("en") or snippet)

    def field(owner, seen, kind, name, stmt):
        if (kind, name) not in seen:
            seen.add((kind, name))
            owner.append(node(kind, name, stmt))

    def contents(body, scope, dataclass=False):
        out, seen = [], set()
        for stmt in scoped_statements(body):
            if isinstance(stmt, definitions):
                kind = "class" if isinstance(stmt, ast.ClassDef) else ("method" if scope == "class" else "function")
                definition = node(kind, stmt.name, stmt)
                out.append(definition)
                decorators = {ast.unparse(d.func if isinstance(d, ast.Call) else d).split(".")[-1] for d in stmt.decorator_list}
                definition["children"] = contents(stmt.body, kind, kind == "class" and "dataclass" in decorators)
                if kind == "method":
                    positional = stmt.args.posonlyargs + stmt.args.args
                    if positional and "staticmethod" not in decorators:
                        receiver = positional[0].arg
                        field_kind = "classvar" if "classmethod" in decorators else "attribute"
                        for inner in scoped_statements(stmt.body):
                            for target in assignment_targets(inner):
                                if isinstance(target, ast.Attribute) and isinstance(target.value, ast.Name) and target.value.id == receiver:
                                    field(out, seen, field_kind, target.attr, inner)
            elif scope in {"module", "class"}:
                for target in assignment_targets(stmt):
                    if isinstance(target, ast.Name):
                        category = "variable" if scope == "module" else "classvar"
                        if scope == "class" and isinstance(stmt, ast.AnnAssign):
                            annotation = ast.unparse(stmt.annotation).strip("\'\\\"").split("[", 1)[0].split(".")[-1]
                            if dataclass and annotation != "ClassVar":
                                category = "parameter" if annotation == "InitVar" else "attribute"
                            elif stmt.value is None and annotation != "ClassVar":
                                category = "field"
                        field(out, seen, category, target.id, stmt)
        return out

    guards = [stmt for stmt in tree.body if is_main_guard(stmt)]
    output = contents([stmt for stmt in tree.body if stmt not in guards], "module")
    for stmt in guards:
        output.extend(contents(stmt.orelse, "module"))
        entry = node("entry", 'if __name__ == "__main__"', stmt)
        entry.update(zh="直接运行这个文件时执行以下语句。", en="Runs these statements when the file is executed directly.")
        for action in stmt.body:
            label = lines[action.lineno - 1].strip()
            entry["children"].append(node("statement", label[:72], action))
        output.insert(0, entry)
    if not guards and PurePosixPath(file["path"]).name == "__main__.py":
        output.insert(0, item("entry", "__main__.py", 1, max(1, len(lines)),
                              "用 python -m 启动包时执行这个模块。", "Python executes this module when launching the package with -m."))
    if not output:
        output = [node("statement", lines[s.lineno - 1].strip()[:72], s) for s in tree.body
                  if not isinstance(s, (ast.Import, ast.ImportFrom)) and not (
                      isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant) and isinstance(s.value.value, str))]
    return output


def data_structure(file):
    code, lang = file["code"], file["language"]
    if lang == "json":
        try:
            value = json.loads(code)
        except (ValueError, RecursionError):
            return []

        def mapping(data):
            result = []
            for key, val in data.items():
                leaf = item("key", key)
                if isinstance(val, dict):
                    leaf["children"] = mapping(val)
                elif isinstance(val, list):
                    leaf.update(zh=f"数组含 {len(val)} 项。", en=f"Array containing {len(val)} items.")
                else:
                    leaf["zh"] = leaf["en"] = json.dumps(val, ensure_ascii=False)[:180]
                result.append(leaf)
            return result
        if isinstance(value, dict):
            return mapping(value)
        if isinstance(value, list):
            return [item("key", "[]", zh=f"数组含 {len(value)} 项。", en=f"Array containing {len(value)} items.")]
    if lang not in {"markdown", "yaml"}:
        return []
    roots, stack, fence = [], [], ""
    scalar_indent = None
    for number, line in enumerate(code.splitlines(), 1):
        if lang == "markdown":
            mark = re.match(r"^ {0,3}(" + r"\x60{3,}|~{3,})", line)
            if mark:
                token = mark[1]
                if not fence:
                    fence = token
                elif token.startswith(fence):
                    fence = ""
                continue
            match = re.match(r"^(#{1,6})\s+(.+)", line) if not fence else None
            kind = "section"
        else:
            indent = len(line) - len(line.lstrip(" "))
            if scalar_indent is not None and (not line.strip() or indent > scalar_indent):
                continue
            scalar_indent = None
            match = re.match(r"^( *)([\w.-]+):(?:\s|$)", line)
            if match and re.match(r"[|>][\d+-]*(?:\s|$)", line[match.end():].strip()):
                scalar_indent = indent
            kind = "key"
        if not match:
            continue
        depth, name = len(match[1]), match[2]
        while stack and stack[-1][0] >= depth:
            stack.pop()
        leaf = item(kind, name, number, number, line.strip(), line.strip())
        (stack[-1][1]["children"] if stack else roots).append(leaf)
        stack.append((depth, leaf))
    return roots


def file_structure(file, parsed=None):
    if parsed is not None:
        found = python_structure(file, parsed)
        if found:
            return found
    roots, owners = [], {}
    for sym in file["symbols"]:
        name = sym["name"]
        parent_name, _, short = name.rpartition(".")
        parent = owners.get(parent_name)
        leaf = item(sym["kind"], short if parent else name, sym["start"], sym["end"], sym["zh"], sym["en"])
        (parent["children"] if parent else roots).append(leaf)
        if sym["kind"] == "class":
            owners[name] = leaf
    if roots:
        return roots
    sections = data_structure(file)
    if sections:
        return sections
    for block in file["blocks"]:
        zh, en = block.get("summary_zh"), block.get("summary_en")
        if zh or en:
            roots.append(item("section", {"zh": zh or en, "en": en or zh}, block["start"], block["end"], zh, en))
    return roots
