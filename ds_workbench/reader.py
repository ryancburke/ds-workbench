"""Launch the same offline reader that can be downloaded and opened without Python."""
import argparse
from pathlib import Path
import webbrowser


PAGE = Path(__file__).with_suffix(".html")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", type=Path, metavar="reader.html",
                        help="Save a standalone copy to open locally. Never replaces an existing file.")
    args = parser.parse_args(argv)
    if args.save:
        if args.save.suffix.lower() != ".html":
            parser.error("Choose an .html filename.")
        try:
            data = PAGE.read_bytes()
            with args.save.open("xb") as out:
                out.write(data)
        except OSError:
            parser.error("Choose a new file in an existing writable directory.")
        print(args.save)
    elif not webbrowser.open(PAGE.resolve().as_uri()):
        print(f"Open this local file in your browser: {PAGE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
