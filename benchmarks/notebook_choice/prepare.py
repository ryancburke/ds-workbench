"""Reconstruct neutral desks without revealing comparator results or the answer key."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from shutil import copyfile

from benchmarks.business.cases import HERE as SOURCE, grocery, manifest, trials
from benchmarks.business.shuffle import shuffle

HERE = Path(__file__).parent
GUIDE = HERE / "guide.md"  # Exact development guide seen in the first sessions.
# Four choices and two Python references per task. Paired successors cross generation.
SEATS = {f"{code}{i}": (task, i <= 4, "6.3" if (i % 2 == 1) != (code == "C") else "6.2")
         for code, task in (("A", "launch"), ("B", "operations"), ("C", "cover"))
         for i in range(1, 7)}
SEED = 514711


def transfer(root, author):
    entries = {}
    for folder, target in (("out", "filed"), ("vault", "retained")):
        (root/target).mkdir()
        for filename, digest in manifest(author/folder).items():
            item = author/folder/filename
            if item.is_symlink() or not item.is_file() or not item.resolve().is_relative_to((author/folder).resolve()):
                raise ValueError("Check every archived file before transfer.")
            dest = root/target/filename
            dest.parent.mkdir(parents=True, exist_ok=True)
            copyfile(item, dest)
            entries[dest.relative_to(root).as_posix()] = digest
    (root/"index.json").write_text(json.dumps(entries, indent=2, sort_keys=True)+"\n")


def prepare(root, seat, *, author=None, guide=GUIDE):
    task, choice, _ = SEATS[seat]
    if (task == "cover") != (author is not None):
        raise ValueError("Only a cover scientist inherits filed work.")
    root.mkdir(parents=True)
    (root/"out").mkdir()
    (root/"vault").mkdir()
    if task == "operations":
        trials(root)
    else:
        grocery(root, task == "cover")
    if task == "cover":
        shuffle(root, SEED)
        copyfile(SOURCE/"launch.md", root/"original.md")
        transfer(root, author)
    primary = (HERE if task == "cover" else SOURCE)/(task+".md")
    request = primary.read_text()+"\n"+(HERE/"work.md").read_text()
    if choice:
        copyfile(guide, root/"guide.md")
        request += ("\nThe optional ds_workbench package is installed alongside the other Python tools. "
                    "Its local guide is guide.md. Choose any tools or combination you would normally use.\n")
    (root/"TASK.md").write_text(request)
    copyfile(HERE/"after.md", root/"after.md")
    return manifest(root)


def commitment(data):
    return sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("seat", choices=SEATS)
    cli.add_argument("desk", type=Path)
    cli.add_argument("--author", type=Path)
    args = cli.parse_args()
    print(commitment(prepare(args.desk, args.seat, author=args.author)))
