"""Static, self-contained view for fixed-horizon reports in a notebook or browser."""
from html import escape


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


def experiment_html(r):
    ev, est = r["evidence"], r.get("estimate")
    arms, ratio = ev["contrast"], ev["sample_ratio"]
    label, colour = {"valid": ("Checks passed", "#00694e"),
                     "caution": ("Review needed", "#8d4a0d"),
                     "not_identified": ("Effect withheld", "#9d2438")}[r["verdict"]]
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
    checks = "".join(f'<p><b>{_text(f["evidence"])}</b> {_text(f["recommendation"])}</p>' for f in r["findings"])
    assumptions = "".join(f"<li>{_text(x)}</li>" for x in r["assumptions"])
    versions = " · ".join(f"{_text(k)} {_text(v)}" for k, v in r["versions"].items())
    roster = (f'Expected {ev["expected_units"]:,} assigned units.'
              if ev["expected_units"] is not None else "Roster size was not independently supplied.")
    return f"""
    <article style="font:14px/1.5 system-ui,sans-serif;color:#153047;background:white;
        border:1px solid #d3dee7;border-radius:14px;padding:clamp(14px,3vw,30px);overflow-wrap:anywhere">
      <header style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px">
        <div style="font-size:11px;letter-spacing:.13em;font-weight:700;color:#42647b">
          DS WORKBENCH &nbsp; / &nbsp; FIXED-HORIZON REVIEW</div>
        <strong style="color:{colour}">{label}</strong>
      </header>
      <h2 style="margin:16px 0 2px;color:#153047;font-size:22px">{_text(ev['outcome_col'])} per {_text(ev['unit_col'])}</h2>
      <div>{_text(arms['treated'])} minus {_text(arms['control'])} · {ev['n']:,} assigned units ·
          {_text(ev.get('snapshot') or 'Local snapshot')}</div>
      {_interval(est, ev) if est else ''}
      <p style="font-size:16px;font-weight:600">{_text(r['summary'])}</p>
      {checks}
      <div style="overflow:auto">
        <table style="width:100%;border-collapse:collapse;font:inherit;font-variant-numeric:tabular-nums">
          <thead><tr><th style="text-align:left">{_text(ev['treatment_col'])}</th>
          {''.join(f'<th {cells}>{x}</th>' for x in ('Assigned', 'Observed', 'Missing', 'Mean'))}
          </tr></thead><tbody>{rows}</tbody>
        </table>
      </div>
      <p>{roster} Treatment share {ratio['observed_treated_share']:.2%}
      (planned {ratio['expected_treated_share']:.2%}). {_text(ratio['test'])} allocation test p {_p(ratio['p_value'])}
      (investigate below {ev['srm_alpha']}).</p>
      <h3 style="font-size:14px;margin-bottom:0;color:#153047">Assumptions for the reviewer</h3>
      <ul style="padding-left:20px;margin-top:5px">{assumptions}</ul>
      <details style="font-size:12px;color:#466076">
        <summary style="cursor:pointer">Reproducibility · {_text(r['review_method'])}</summary>
        <p>{versions}</p><p>Data fingerprint<br><code>{_text(ev['data_digest'])}</code></p>
      </details>
    </article>"""
