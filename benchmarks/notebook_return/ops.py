"""Ordinary pandas helpers for the operations team. Text labels and IDs only.

Use reconcile on a close or readiness on an export with a reporting delay.
Both return a dictionary with 'ok', 'table' (DataFrame), and 'unexpected'.
These functions cannot attest to the source. Check sign-off separately.
"""
if __package__:
    from benchmarks.pandas_choice import team_pandas as _team
else:
    import team_pandas as _team


def _report(result):
    table = result["by_arm"].rename(columns={"units": "assigned"})
    table["overlap"] = table.missing + table.repeated + table.wrong_arm - table.affected
    table["extra_rows"] = table.rows - table.assigned + table.missing
    out = {k: v for k, v in result.items() if k != "by_arm"}
    return dict(out, table=table)


def reconcile(frame, ledger, *, key, arm, assigned=None):
    """Check a frame against the original roster before aggregating.

    ok requires one row per ID, all arms correct and no unexpected IDs.
    table tracks missing, repeated and wrong_arm by assigned label, overlap
    and affected (distinct assignments). unexpected is separate. Pass the
    log's arm column as assigned when its name differs from the frame.
    """
    return _report(_team.audit(frame, ledger, key=key, arm=arm, assigned=assigned))


def readiness(frame, ledger, *, key, arm, days, delay, now, through, assigned=None):
    """Reconcile plus elapsed follow-up by ledger.assigned_at, in whole 24-hour days.

    ready requires ok (roster only), now >= earliest and through >= required_through.
    Counts in table split the ledger once into open, source_only, lag_only, both
    and covered per assigned arm. Supply aware times. The independent source
    attestation is outside this check.
    """
    result = _team.delivery(frame, ledger, key=key, arm=arm, assigned=assigned,
                            days=days, delay=delay, now=now, through=through)
    return _report(result)
