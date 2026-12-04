"""Resume an authoring prompt by matching its content to the agent's saved answer."""
import hashlib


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
