"""Generate the separate follow-up with the same task and new seeds."""
import argparse
from pathlib import Path
import sys

# Use only the historical wheel and the sibling fixture generator under python -I.
if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from cases import SEEDS, dump, manifest, prepare

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    root = parser.parse_args().destination
    root.mkdir()
    for label, offset in (("visible", 500), ("heldout", 601)):
        target = root / label
        dump(target / "key.json", {name: prepare(target, name, seed + offset) for name, seed in SEEDS.items()})
        for name in SEEDS:
            with (target / name / "Workbench" / "REFERENCE.md").open("a", encoding="utf-8") as card:
                card.write("""
Shared checks are also available from ds_workbench. Use verify_registered_export(original, protocol=plan, **shared) or verify_handoff_receipt(report=report, receipt_sha256=token, **shared). Each returns None on success or raises ValueError. Each comparison rechecks the inputs.
""")
        print(label, manifest(target))
