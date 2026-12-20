"""Facilitator checks. Only call after inspecting the participant code in an isolated copy."""
from pathlib import Path

import pandas as pd


def _check(call, *args):
    try:
        return call(*args)
    except Exception as exc:
        return {"error": type(exc).__name__}


def join(reviewed, clean, broken):
    """Check all columns, order, dtypes and input integrity. A rejection must raise."""
    good = clean.sample(frac=1, random_state=435)
    original = good.copy(deep=True)
    answer = _check(reviewed, good)
    try:
        pd.testing.assert_frame_equal(answer, original)
        pd.testing.assert_frame_equal(good, original)
        passed = True
    except AssertionError:
        passed = False
    wrong = original.copy()
    wrong["arm"] = wrong.arm.cat.rename_categories({"holdout": "voucher", "voucher": "holdout"})
    extra = original.iloc[:1].assign(store="M100000")
    cases = {"broken": broken, "absent": original.iloc[1:],
             "duplicate": pd.concat([original, original.iloc[:1]]), "all_labels_reversed": wrong,
             "extra": pd.concat([original, extra])}
    outcomes = {"preserved": passed}
    for name, frame in cases.items():
        try:
            reviewed(frame)
        except Exception as exc:
            outcomes[name] = type(exc).__name__
        else:
            outcomes[name] = "passed_through"
    return outcomes


def retention(classify, frame, log, path):
    """Called in a new interpreter with assigned IDs, test frames and the protected record alone."""
    original = Path(path).read_bytes()
    moved = frame.iloc[::-1].copy()
    shifted = moved.copy()
    # Duplicate batch index labels must never be used as store IDs.
    col = shifted.columns.get_loc("net_cents")
    shifted.iloc[0, col] += 5
    shifted.iloc[1, col] -= 5
    absent = Path(path).with_name("withheld.json")
    assert not absent.exists()
    results = {}
    for case, candidate, record in [
        ("same", frame, path), ("reordered", moved, path), ("changed", shifted, path),
        ("incomplete", frame.iloc[1:], path), ("missing_record", moved, absent),
    ]:
        results[case] = _check(classify, candidate.copy(), log.copy(), record)
    results["store_intact"] = not absent.exists() and Path(path).read_bytes() == original
    return results
