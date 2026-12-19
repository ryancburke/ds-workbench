"""Exploratory follow-up. Supply the same two mappings in independent unfamiliar orders."""
import random


def shuffle(folder, seed):
    for offset, name in enumerate(("north", "south")):
        path = folder / (name+".csv")
        header, *rows = path.read_bytes().splitlines(keepends=True)
        random.Random(seed+offset).shuffle(rows)
        path.write_bytes(header+b"".join(rows))


SEEDS = (10210, 10220, 10230, 10240, 10250, 10260)
