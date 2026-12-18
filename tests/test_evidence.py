"""The signature, intake, scope and objection checks must agree at every round."""
from copy import deepcopy
import json

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import pytest

from ds_workbench import (AssignmentError, close_round, protocol_digest, sign_review, sign_source,
                          start_collection, verify_collection)
from ds_workbench.follow_up_cli import main
from examples.collect_evidence import billing, run, stamp


@pytest.fixture
def case():
    req, plan, log, exports = billing()
    keys = {k: Ed25519PrivateKey.generate() for k in ("billing", "audit", "operations", "custody")}
    public = {k: v.public_key().public_bytes_raw().hex() for k, v in keys.items()}
    head = req["checkpoint_sha256"]
    book = start_collection(req, request_sha256=protocol_digest(req), checkpoint_sha256=head,
                            custodian="custody", public_keys=public)
    pin = protocol_digest(book["case"])
    pins = dict(case_sha256=pin, checkpoint_sha256=head, head_sha256=pin, receipts=[])
    return book, pins, dict(keys=keys, plan=plan, log=log, exports=exports)


def source(book, pins, data, day, choice="ledger", **opts):
    args = dict(assignments=data["log"], plan=data["plan"], signing_key=data["keys"]["billing"],
                export=choice, version=f"v{day}", ticket="issue-42", reason="Ledger check",
                complete_through=stamp(day, 8), issued_at=stamp(day, 9))
    return sign_source(book, data["exports"][choice], **(args | opts), **pins)


def panel(book, pins, data, day, src, votes=("accept", "accept"), answers=None):
    rows = [src]
    for name, vote in zip(("audit", "operations"), votes):
        rows.append(sign_review(book, src, reviewer=name, signing_key=data["keys"][name],
                                decision=vote, reason="Checked this source", reviewed_at=stamp(day, 10),
                                addresses=(answers or {}).get(name), **pins))
    return rows


def commit(book, pins, data, day, rows, **opts):
    ids = list(map(protocol_digest, rows))
    args = dict(signing_key=data["keys"]["custody"], submission_receipts=ids, closed_at=stamp(day))
    new = close_round(book, rows, **(args | opts), **pins)
    updated = dict(pins, head_sha256=protocol_digest(new["rounds"][-1]), receipts=pins["receipts"]+ids)
    return new, updated, verify_collection(new, **updated)


def test_multi_round_dissent_never_disappears_silently(case):
    book, pins, data = case
    old = deepcopy(book)
    rows = panel(book, pins, data, 21, source(*case, 21), votes=("object", "object"))
    first, p1, one = commit(*case, 21, rows)
    refs = {item["reviewer"]: item["receipt"] for item in one["open_objections"]}
    assert book == old and refs == {"audit": protocol_digest(rows[1]), "operations": protocol_digest(rows[2])}
    assert one["issues"] == ["objection"] and not one["selected"]
    s2 = source(first, p1, data, 22)
    with pytest.raises(ValueError, match="original reviewer"):
        panel(first, p1, data, 22, s2, answers={"operations": [refs["audit"]]})
    rows = panel(first, p1, data, 22, s2, answers={"audit": [refs["audit"]]})
    second, p2, two = commit(first, p1, data, 22, rows)
    assert two["issues"] == ["unanswered_objection"] and two["selected"] is None
    assert [r["reviewer"] for r in two["open_objections"]] == ["operations"]
    with pytest.raises(ValueError, match="original reviewer"):
        panel(second, p2, data, 23, source(second, p2, data, 23), answers={"audit": [refs["audit"]]})
    rows = panel(second, p2, data, 23, source(second, p2, data, 23), answers={"operations": [refs["operations"]]})
    third, p3, three = commit(second, p2, data, 23, rows)
    assert three["action"] == "resume_review" and not three["open_objections"]
    assert [r["objections"] for r in three["history"]] == [2, 1, 0]
    assert verify_collection(json.loads(json.dumps(third)), **p3) == three
    assert "Superseded" in str(three) and "No new test" in three._repr_html_()
    assert "Checked this source" not in json.dumps(three) + str(three) + three._repr_html_()


def test_not_even_an_acceptance_in_a_contested_round_can_remove_dissent(case):
    rows = panel(*case, 21, source(*case, 21), votes=("object", "accept"))
    first, pins, one = commit(*case, 21, rows)
    args = first, pins, case[2]
    ref = one["open_objections"][0]["receipt"]
    for votes in (("accept", "abstain"), ("accept", "object"), ("accept",)):
        more = panel(*args, 22, source(*args, 22), votes=votes, answers={"audit": [ref]})
        _, _, result = commit(*args, 22, more)
        assert result["action"] == "hold" and ref in {r["receipt"] for r in result["open_objections"]}
    with pytest.raises(ValueError, match="Only explicit"):
        panel(*args, 22, source(*args, 22), votes=("abstain",), answers={"audit": [ref]})


def test_source_checks_literal_account_mapping_and_registered_roster(case):
    book, pins, data = case
    frame = data["exports"]["ledger"]
    with pytest.raises(ValueError, match="by account"):
        source(*case, 21, export="adjustment")
    a = source(*case, 21)
    reordered = frame.iloc[::-1].copy()
    reordered["revenue"] += "0"
    data["exports"]["ledger"] = reordered
    assert source(*case, 21) == a
    reordered.loc[0, "revenue"] = "0.251"
    with pytest.raises(ValueError, match="precision"):
        source(*case, 21)
    reordered.loc[0, "arm"] = "B"
    with pytest.raises(AssignmentError):
        source(*case, 21)


@pytest.mark.parametrize("role", ["billing", "operations", "custody"])
def test_keys_and_roles_are_distinct(case, role):
    book, pins, data = case
    case_info = book["case"]
    req = case_info["request"]
    keys = dict(case_info["public_keys"], audit=case_info["public_keys"][role])
    with pytest.raises(ValueError, match="distinct"):
        start_collection(req, request_sha256=protocol_digest(req), checkpoint_sha256=pins["checkpoint_sha256"],
                         public_keys=keys, custodian="custody")
    with pytest.raises(ValueError, match="signature"):
        sign_review(book, source(*case, 21), reviewer="audit", signing_key=data["keys"][role],
                    decision="accept", reviewed_at=stamp(21, 10), reason="Accepted", **pins)


@pytest.mark.parametrize("defect", ["omitted", "added", "duplicate", "changed", "bad_source", "signer",
                                    "early", "wrong_source", "other_case", "signature"])
def test_refuse_to_seal_unverifiable_intake(case, defect):
    book, pins, data = case
    rows = panel(*case, 21, source(*case, 21))
    opts = {}
    if defect == "omitted":
        opts["submission_receipts"] = list(map(protocol_digest, rows))
        rows.pop()
    elif defect == "added":
        opts["submission_receipts"] = list(map(protocol_digest, rows[:-1]))
    elif defect == "duplicate":
        rows.append(rows[1])
    elif defect == "changed":
        rows[1]["body"]["data"]["decision"] = "object"
    elif defect == "bad_source":
        rows[0]["body"]["data"]["reason"] = "Tampered"
    elif defect == "signer":
        opts["signing_key"] = data["keys"]["audit"]
    elif defect == "early":
        opts["closed_at"] = stamp(21, 9)
    elif defect == "wrong_source":
        rows[0] = source(*case, 21, "adjustment")
    elif defect == "other_case":
        rows[0]["body"]["case_sha256"] = "0"*64
    else:
        rows[1]["signature"] = "n/a"
    with pytest.raises(ValueError):
        commit(*case, 21, rows, **opts)
    assert book["rounds"] == [] and pins["receipts"] == []


@pytest.mark.parametrize("defect", ["case", "checkpoint", "receipt", "extra", "head", "prior", "closure",
                                    "rollback", "order", "fork", "keys", "unknown"])
def test_replay_rejects_rewrites_even_after_local_rehash(case, defect):
    book, pins, data = case
    rows = panel(*case, 21, source(*case, 21))
    one, p1, _ = commit(*case, 21, rows)
    prior = one, p1, data
    more = panel(*prior, 22, source(*prior, 22))
    two, p2, _ = commit(*prior, 22, more)
    if defect in ("case", "checkpoint", "head"):
        p2[defect + "_sha256"] = "0"*64
    elif defect == "receipt":
        p2["receipts"].pop()
    elif defect == "extra":
        p2["receipts"].append("0"*64)
    elif defect == "prior":
        two["rounds"][0]["submissions"][0]["body"]["data"]["reason"] = "Tampered"
    elif defect == "closure":
        two["rounds"][1]["closed_at"] = stamp(23)
        p2["head_sha256"] = protocol_digest(two["rounds"][-1])
    elif defect == "rollback":
        two = one
    elif defect == "order":
        two["rounds"].reverse()
    elif defect == "fork":
        two, _, _ = commit(*prior, 23, more)
    elif defect == "keys":
        two["case"]["public_keys"]["audit"] = "1"*64
    else:
        two["rounds"][-1]["override"] = True
    with pytest.raises(ValueError):
        verify_collection(two, **p2)


def test_cross_round_replay_conflict_and_date_checks(case):
    book, pins, data = case
    with pytest.raises(ValueError, match="No closed round"):
        verify_collection(book, **pins)
    rows = panel(*case, 21, source(*case, 21))
    one, p1, _ = commit(*case, 21, rows)
    later = one, p1, data
    with pytest.raises(ValueError, match="another case or round"):
        commit(*later, 22, rows)
    with pytest.raises(ValueError, match="issue time"):
        source(*later, 21)
    with pytest.raises(ValueError, match="current signed"):
        sign_review(one, source(*later, 22), reviewer="audit", signing_key=data["keys"]["audit"],
                    decision="accept", reviewed_at=stamp(22, 8), reason="Too early", **p1)
    _, _, result = commit(*case, 21, rows+[source(*case, 21, "adjustment")])
    assert result["issues"] == ["competing_sources"]
    _, _, result = commit(*case, 21, rows[:2])
    assert result["issues"] == ["panel_incomplete"]
    _, _, result = commit(*case, 21, [])
    assert result["issues"] == ["no_source"]


def test_cli_refuses_old_acceptance_even_if_it_was_once_valid(tmp_path, monkeypatch, capsys):
    folder = tmp_path / "demo"
    run(folder)
    monkeypatch.chdir(folder)
    capsys.readouterr()
    for i, status in enumerate((1, 1, 0, 1), 1):
        cmd = ["verify-collection", f"round-{i}/history.json", "--register", f"round-{i}/register.json",
               "--json", f"result-{i}.json", "--html", f"out-{i}.html"]
        assert main(cmd) == status and "rollout" in capsys.readouterr().out
        assert json.loads((folder / f"result-{i}.json").read_bytes()) == json.loads(
            (folder / f"round-{i}/summary.json").read_bytes())
        assert main(cmd) == 2
    assert main(["verify-collection", "round-3/history.json", "--register", "round-4/register.json",
                 "--json", "old.json"]) == 2
    assert not (folder / "old.json").exists()
