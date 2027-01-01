"""Separate, matched successor exercise after the first interviews."""
import json

from . import prepare as p, team_guide


def issue(folder, seat, policy, probe="original"):
    import ds_workbench as ds

    _, first, _, case = p.SEATS[seat]
    p.issue(folder, "successor", case, first, probe)
    book = folder/"dashboard.ipynb"
    book.write_text(book.read_text().replace("carry.json", "review.md"))
    old = json.loads(policy.read_text())
    open_policy = ds.open_review if "schema" in old else team_guide.open_review
    prior = open_policy(policy)
    new = prior.save(folder/"review.md")
    if open_policy(new).sha256 != prior.sha256:
        raise ValueError("The handoff altered the settings.")
    return p.manifest(folder)
