"""Build an offline code reader from a local repository."""
import argparse
from pathlib import Path
import webbrowser

from .annotate import write_notes
from .authoring import AwaitingAnswer
from .build import build


def main(argv=None):
    parser = argparse.ArgumentParser(prog="mcr", description=__doc__)
    parser.add_argument("repo", nargs="?", type=Path, default=Path.cwd(),
                        help="source directory (default: current directory)")
    parser.add_argument("-o", "--out", type=Path, help="output HTML (default: REPO/reader.html)")
    parser.add_argument("--annotations", type=Path, help="use an existing directory of bilingual annotations")
    parser.add_argument("--open", action="store_true", help="open the result in your default browser")
    parser.add_argument("--map-only", action="store_true", help="preview the map without commissioning missing notes")
    args = parser.parse_args(argv)
    repo = args.repo.resolve()
    output = (args.out or repo / "reader.html").absolute()
    if not repo.is_dir():
        parser.error(f"Source directory does not exist: {repo}")
    if args.annotations and not args.annotations.is_dir():
        parser.error(f"Annotation directory does not exist: {args.annotations}")
    if output.suffix.lower() != ".html" or output.is_symlink():
        parser.error("Choose an .html output file.")
    try:
        if output.exists():
            with output.open("rb") as handle:
                header = handle.read(4096)
            if b"Make Code Readable</title>" not in header or b"--code-font-size" not in header:
                parser.error(f"Output already exists. Choose another path with -o: {output}")
        output.parent.mkdir(parents=True, exist_ok=True)
        if not args.map_only and not args.annotations:
            write_notes(repo)
        build(str(repo), args.annotations, str(output), map_only=args.map_only)
    except AwaitingAnswer as waiting:
        parser.exit(3, f"{waiting}\n")
    except (OSError, ValueError) as error:
        parser.exit(1, f"Could not build reader: {error}\n")
    kind = "Map preview" if args.map_only else "Fully annotated reader"
    print(f"{kind} ready: {output.as_uri()}")
    if args.open:
        webbrowser.open(output.as_uri())


if __name__ == "__main__":
    main()
