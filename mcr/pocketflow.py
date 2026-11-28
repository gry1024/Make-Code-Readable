"""Run PocketFlow's tutorial workflow with the calling agent as its author.

python -m mcr.pocketflow REPO [--max-concepts N] [--source-url URL]
On a pending prompt, write its sibling .answer.md and repeat the command.
"""
import argparse
import hashlib
import json
from pathlib import Path

from .scan import scan


class AwaitingAnswer(Exception):
    pass


def responder(folder, stage):
    def respond(prompt):
        digest = hashlib.sha256(prompt.encode()).hexdigest()[:20]
        path = folder / f"{stage}-{digest}.prompt.md"
        answer = path.with_suffix("").with_suffix(".answer.md")
        if answer.exists():
            return answer.read_text(encoding="utf8")
        folder.mkdir(parents=True, exist_ok=True)
        path.write_text(prompt, encoding="utf8")
        raise AwaitingAnswer(f"Read {path}\nWrite {answer} and rerun.")
    return respond


def generate(repo, max_concepts, url):
    from pocketflow import Flow, Node
    from .pocketflow_nodes import (
        IdentifyAbstractions, AnalyzeRelationships, OrderChapters,
        WriteChapters, CombineTutorial,
    )

    class FetchRepo(Node):
        def exec(self, _):
            manifest = repo / ".mcr" / "manifest.json"
            listing = json.loads(manifest.read_text("utf8")) if manifest.is_file() else scan(str(repo), 5, 1200)
            paths = [f["path"] for batch in listing["batches"] for f in batch["files"]]
            return [(p, (repo / p).read_text(encoding="utf8", errors="replace"))
                    for p in paths if p != "reader.html"]

        def post(self, shared, prep, result):
            shared["files"] = result

    book = repo / ".mcr" / "tutorial"
    drafts = repo / ".mcr" / "pocketflow"
    nodes = [FetchRepo(), IdentifyAbstractions(), AnalyzeRelationships(),
             OrderChapters(), WriteChapters(), CombineTutorial()]
    for node in nodes[1:-1]:
        node.respond = responder(drafts, type(node).__name__)
    for left, right in zip(nodes, nodes[1:]):
        left >> right
    shared = dict(project_name=repo.name, repo_url=url, language="chinese",
                  output_dir=str(book / "zh"), max_abstraction_num=max_concepts)
    Flow(start=nodes[0]).run(shared)
    # Translate the same completed edition so concepts, references and order agree.
    en = book / "en"
    en.mkdir(parents=True, exist_ok=True)
    translate = responder(drafts, "Translate")
    for name in ["index.md"] + [f["filename"] for f in nodes[-1].prep(shared)["chapter_files"]]:
        original = (book / "zh" / name).read_text("utf8")
        prompt = ("Translate this entire tutorial page into natural English. Preserve every link "
                  "destination, Markdown structure, code and Mermaid node identifiers. Translate "
                  "diagram labels, chapter titles and explanations. Return Markdown only.\n\n" + original)
        (en / name).write_text(translate(prompt), encoding="utf8")
    return book


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    parser.add_argument("--max-concepts", type=int, default=10)
    parser.add_argument("--source-url")
    args = parser.parse_args()
    try:
        print(generate(args.repo.resolve(), args.max_concepts, args.source_url))
    except AwaitingAnswer as waiting:
        print(waiting)
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
