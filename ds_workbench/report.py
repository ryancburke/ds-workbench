"""Static, self-contained view for fixed-horizon reports in a notebook or browser."""
from html import escape

from .core.protocol import receipt_digest


def _text(value):
    return escape(str(value))


def _p(value):
    return "&lt; 0.0001" if value < .0001 else f"= {value:.4g}"


def _interval(est, ev):
    binary = ev["outcome_type"] == "binary"
    factor = 100 if binary else 1
    units = "percentage points" if binary else "outcome units"
    lower, upper, point = [est[k] * factor for k in ("ci_low", "ci_high", "effect")]
    target = ev.get("minimum_effect")
    if target is not None:
        target *= factor
    left, right = min(0, lower), max(0, upper, target or 0)

    def pos(x):
        return 5 + 90 * ((x - left) / (right - left))

    threshold = ""
    if target is not None:
        threshold = (f'<span style="position:absolute;left:{pos(target):.5f}%;height:100%;'
                     'border-left:2px dashed #ad5b15"></span>')
    marker = (f'<span style="color:#854510"> · Dashed line at the minimum of {target:g}</span>'
              if target is not None else "")
    return f"""
    <section style="margin:16px 0;background:#f1f6fa;padding:18px;border-radius:10px">
      <div style="font-size:13px;font-weight:600">Effect in {units}</div>
      <div style="display:flex;align-items:baseline;gap:14px;flex-wrap:wrap">
        <b style="font-size:28px;letter-spacing:-.03em">{point:+.5g}</b>
        <span>95% interval from {lower:+.5g} to {upper:+.5g}</span>
      </div>
      <div aria-hidden="true" style="position:relative;margin:12px 0;height:40px">
        <div style="position:absolute;top:20px;width:100%;height:1px;background:#a0b2c2"></div>
        <span style="position:absolute;left:{pos(0):.5f}%;height:100%;border-left:2px solid #53667c"></span>
        {threshold}
        <span style="position:absolute;left:{pos(lower):.5f}%;width:{pos(upper)-pos(lower):.5f}%;
          top:17px;height:7px;background:#176388;border-radius:4px"></span>
        <span style="position:absolute;left:{pos(point):.5f}%;top:11px;width:15px;height:15px;background:#082f49;
          border-radius:50%;border:2px solid white;transform:translateX(-50%);box-sizing:content-box"></span>
      </div>
      <div style="font-size:12px;color:#40566c">Solid line at zero{marker}</div>
      <div style="margin-top:10px">{_text(est['interval_method'])} interval · {_text(est['test'])}
        · p {_p(est['p_value'])}</div>
    </section>"""


def _arm_table(ev, est):
    arms, ratio = ev["contrast"], ev["sample_ratio"]
    cells = 'style="padding:9px 5px;text-align:right;border-bottom:1px solid #dde5ed"'
    rows = ""
    for arm in ("treated", "control"):
        count = ratio["n_" + arm]
        missing = ev["missing_by_arm"][arm]
        mean = "—"
        if est:
            m = est["mean_" + arm]
            mean = f"{m:.3%}" if ev["outcome_type"] == "binary" else f"{m:.6g}"
        rows += (f'<tr><th scope="row" style="text-align:left">{_text(arms[arm])}</th>'
                 + "".join(f'<td {cells}>{x}</td>' for x in (f"{count:,}", f"{count-missing:,}", f"{missing:,}", mean))
                 + "</tr>")
    roster = (f'Expected {ev["expected_units"]:,} assigned units.'
              if ev["expected_units"] is not None else "Roster size was not independently supplied.")
    return f"""
      <div style="overflow:auto">
        <table style="width:100%;border-collapse:collapse;font:inherit;font-variant-numeric:tabular-nums">
          <thead><tr><th style="text-align:left">{_text(ev['treatment_col'])}</th>
          {''.join(f'<th {cells}>{x}</th>' for x in ('Assigned', 'Observed', 'Missing', 'Mean'))}
          </tr></thead><tbody>{rows}</tbody>
        </table>
      </div>
      <p>{roster} Treatment share {ratio['observed_treated_share']:.2%}
      (planned {ratio['expected_treated_share']:.2%}). {_text(ratio['test'])} allocation test p {_p(ratio['p_value'])}
      (investigate below {ev['srm_alpha']}).</p>"""


def _assignment(r):
    ev, plan = r["evidence"], r.get("protocol")
    if not plan:
        return '<p style="color:#854510"><b>Exploratory review</b> · No independent assignment check</p>'
    audit = ev["reconciliation"]
    ok = ev["assignment_status"] == "reconciled"
    if ok:
        text = f"All {ev['n']:,} assignments match the registered log."
    elif audit["log_sha256"] != plan["assignments_sha256"] or audit.get("counts_scope") == "supplied_tables_only":
        text = "Assignment log unverified. Differences from the registered roster are unknown."
    else:
        text = (f"{audit['missing_units']:,} missing · {audit['unexpected_units']:,} unexpected · "
                f"{audit['wrong_arm']:,} assigned to a different arm")
    colour = "#00694e" if ok else "#9d2438"
    source = "Original log matched" if audit["log_sha256"] == plan["assignments_sha256"] else "Log fingerprint changed"
    return f"""
    <section style="margin:15px 0;padding-left:12px;border-left:3px solid {colour}">
      <div style="color:{colour}"><b>{text}</b></div>
      <div>{_text(plan['experiment_id'])} · {_text(plan['outcome_window'])}</div>
      <div>{source} · {_text(plan['assignment_snapshot'])} · {plan['expected_units']:,} expected</div>
    </section>"""


def _handoff(r):
    data = r.get("handoff")
    if not data:
        return "Check the original handoff files for this older report.", None
    if data["status"] != "issued":
        return "No receipt issued. " + data["reason"], None
    try:
        pin = receipt_digest(r)
    except ValueError:
        return "Report changed. Recover the original before comparing deliveries.", None
    return ("Receipt included in the JSON report. Save that file and record this digest independently at issuance. "
            "A match checks inputs only. Keep the original export for exact replay."), pin


def _disclosure(r):
    note = r.get("override")
    if not note:
        return '<p style="color:#495e6d">No override declared. Work outside this review is not tracked.</p>'
    return f"""
    <section style="border-left:4px solid #a1323e;background:#fff2ef;padding:12px 16px;margin:12px 0">
      <strong style="color:#932337">Analyst override · Decision on hold</strong>
      <div>The figures in this review refer only to the original analysis.</div>
      <div style="margin-top:5px"><b>Separate action</b> · {_text(note['action'])}</div>
      <div><b>Reason</b> · {_text(note['reason'])}</div>
    </section>"""


def experiment_text(r):
    """Plain-text fallback for print(), terminals and notebook logs."""
    ev = r["evidence"]
    labels = ev["contrast"]
    name = r.get("protocol", {}).get("experiment_id") or ev.get("snapshot") or "Local review"
    lines = [f"{name} · {r['verdict']} · {ev['outcome_col']} per {ev['unit_col']} "
             f"({labels['treated']} minus {labels['control']})"]
    if ev.get("assignment_status") == "reconciled":
        lines.append(f"All {ev['n']:,} assignments match the registered log.")
    lines.append(r["summary"])
    note = r.get("override")
    if note:
        lines.extend(["Analyst override · Decision on hold", f"Separate action · {note['action']}",
                      f"Reason · {note['reason']}"])
    else:
        lines.append("No override declared. Work outside this review is not tracked.")
    if "estimate" in r and r["verdict"] in {"valid", "caution"}:
        est = r["estimate"]
        units = "absolute risk difference" if ev["outcome_type"] == "binary" else "outcome units"
        lines.append(f"{est['effect']:+.6g} ({units}) · 95% {est['interval_method']} interval "
                     f"[{est['ci_low']:+.6g}, {est['ci_high']:+.6g}]")
        if ev.get("minimum_effect") is not None:
            lines.append(f"Minimum improvement {ev['minimum_effect']:.6g}")
    for finding in r["findings"]:
        lines.extend([finding["evidence"], finding["recommendation"]])
    if not r["findings"]:
        lines.extend(r["next_steps"])
    lines.extend(r.get("limitations", []))
    message, pin = _handoff(r)
    lines.append(message)
    if pin:
        lines.append(f"Receipt SHA-256 · {pin}")
    return "\n".join(lines)


def experiment_html(r, *, include_handoff=True):
    ev, est = r["evidence"], r.get("estimate")
    arms = ev["contrast"]
    label, colour = {"valid": ("Ready for review", "#00694e"),
                     "caution": ("Review needed", "#8d4a0d"),
                     "not_identified": ("Effect withheld", "#9d2438")}[r["verdict"]]
    if r["verdict"] == "valid" and not r.get("protocol"):
        label, colour = "Exploratory", "#8d4a0d"
    if r["verdict"] == "valid" and r.get("override"):
        label, colour = "Decision on hold", "#9d2438"
    message, pin = _handoff(r)
    digest_line = (f'<div style="margin:8px 0"><b>Receipt SHA-256</b><br><code>{pin}</code></div>'
                   if pin else "")
    limits = "".join(f"<li>{_text(x)}</li>" for x in r.get("limitations", []))
    steps = "" if r["findings"] else "".join(f"<p>{_text(x)}</p>" for x in r["next_steps"])
    hashes = {"Data fingerprint": ev["data_digest"], "Review SHA-256": r.get("review_sha256")}
    if r.get("protocol"):
        hashes.update({"Protocol SHA-256": r["protocol_sha256"],
                       "Registered assignments": r["protocol"]["assignments_sha256"],
                       "Supplied log": ev["reconciliation"]["log_sha256"],
                       "Analysis assignments": ev["reconciliation"]["table_assignments_sha256"]})
    lineage = "".join(f"<p>{key}<br><code>{_text(val)}</code></p>" for key, val in hashes.items() if val)
    checks = "".join(f'<p><b>{_text(f["evidence"])}</b> {_text(f["recommendation"])}</p>' for f in r["findings"])
    assumptions = "".join(f"<li>{_text(x)}</li>" for x in r["assumptions"])
    versions = " · ".join(f"{_text(k)} {_text(v)}" for k, v in r["versions"].items())
    handoff = f"""
      <section style="margin:16px 0;padding:14px 16px;border:1px solid #bbd0dc;border-radius:8px">
        <b>Handoff</b>
        <div>{_text(message)}</div>{digest_line}
      </section>""" if include_handoff else ""
    return f"""
    <article style="font:14px/1.5 system-ui,sans-serif;color:#153047;background:white;
        border:1px solid #d3dee7;border-radius:14px;padding:clamp(14px,3vw,30px);overflow-wrap:anywhere">
      <header style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px">
        <div style="font-size:11px;letter-spacing:.13em;font-weight:700;color:#42647b">
          DS WORKBENCH &nbsp; / &nbsp; FIXED-HORIZON REVIEW</div>
        <strong style="color:{colour}">{label}</strong>
      </header>
      <h2 style="margin:16px 0 2px;color:#153047;font-size:22px">{_text(ev['outcome_col'])} per {_text(ev['unit_col'])}</h2>
      <div>{_text(arms['treated'])} minus {_text(arms['control'])} · {ev['n']:,} rows ·
          {_text(ev.get('snapshot') or 'Local snapshot')}</div>
      <p style="font-size:16px;font-weight:600">{_text(r['summary'])}</p>
      {_disclosure(r)}
      {checks}{steps}
      {_interval(est, ev) if est else ''}
      <section style="background:#fff8e9;padding:12px 16px;border-radius:8px;color:#664010">
        <strong>Limits on interpretation</strong>
        <ul style="padding-left:20px;margin:5px 0">{limits}</ul>
      </section>
      {_assignment(r)}
      {_arm_table(ev, est) if "sample_ratio" in ev else ""}
      <h3 style="font-size:14px;margin-bottom:0;color:#153047">Assumptions for the reviewer</h3>
      <ul style="padding-left:20px;margin-top:5px">{assumptions}</ul>
      {handoff}
      <details style="font-size:12px;color:#466076">
        <summary style="cursor:pointer">Reproducibility · {_text(r['review_method'])}</summary>
        <p>{versions}</p>{lineage}
      </details>
    </article>"""
