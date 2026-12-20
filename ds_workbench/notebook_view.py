"""Self-contained notebook views. No JavaScript, kernel-specific imports or network requests."""
from html import escape
import json

from . import inspection
from .report import experiment_html


def delivery_table(rows, *, timed=True):
    def table(title, keys):
        labels = "".join(f'<th scope="col" style="padding:6px">{name}</th>' for name in keys.values())
        body = ""
        for row in rows:
            numbers = "".join(f'<td style="padding:6px">{row[k]:,}</td>' for k in keys)
            body += f'<tr><th scope="row">{escape(str(row["arm"]))}</th>{numbers}</tr>'
        return (f'<div style="overflow:auto;margin-top:12px"><table style="width:100%;text-align:right;font-size:13px">'
                f'<caption style="text-align:left;font-weight:bold">{title}</caption>'
                f'<thead><tr style="background:#edf4f2"><th scope="col">Arm</th>{labels}</tr></thead>'
                f'<tbody>{body}</tbody></table></div>')

    content = table("Waiting on · each assignment appears once",
                    dict(covered="Covered", open="Open window", source_only="Source only",
                         lag_only="Lag only", both="Both")) if timed else table(
        "By assigned arm", dict(assigned="Assigned", rows="Delivered rows", extra_rows="Extra rows",
                                conflicting_arms="Conflicting labels"))
    if "affected" in rows[0]:
        content += table("Assignment discrepancies · affected counts distinct units",
                         dict(missing="Missing", repeated="Repeated", wrong_arm="Wrong arm",
                              overlap="Repeated and wrong", affected="Affected"))
    return ('<section style="color:#153541;background:white;padding:2px 14px 12px;border-radius:12px;'
            'font:14px/1.5 system-ui;overflow-wrap:anywhere">' + content + '</section>')


class Card:
    def __init__(self, label, title, detail, action, code="", *, caution=False):
        self.label, self.title, self.detail, self.action = label, title, detail, action
        self.code, self.caution = code, caution

    def __str__(self):
        return "\n".join(filter(None, (self.label, self.title, self.detail, self.action, self.code)))

    def __repr__(self):
        return str(self)

    def _repr_html_(self):
        color, tint = ("#8d3c10", "#fff4e8") if self.caution else ("#07655c", "#e7f6f1")
        example = (f'<pre style="white-space:pre-wrap;overflow-wrap:anywhere;margin:10px 0 0;'
                   f'font-size:13px;color:#183541;background:transparent"><code>{escape(self.code)}</code></pre>'
                   if self.code else "")
        return f"""<section style="font:15px/1.5 system-ui,sans-serif;color:#193642;background:#fff;
            border:1px solid #d3dedf;border-radius:14px;padding:20px;overflow-wrap:anywhere">
          <div style="font-size:11px;font-weight:700;letter-spacing:1.3px;color:{color}">
            DS WORKBENCH &nbsp; / &nbsp; {escape(self.label.upper())}</div>
          <div style="font-size:22px;font-weight:650;margin:6px 0">{escape(self.title)}</div>
          <div>{escape(self.detail)}</div>
          <div style="margin-top:14px;background:{tint};border-radius:8px;padding:12px 14px;color:{color}">
            {escape(self.action)}{example}</div>
        </section>"""


class ReviewView:
    """Plain data stays accessible without letting notebook edits change the saved evidence."""

    def __init__(self, report, *, verified=False):
        self.__saved = json.dumps(report, allow_nan=False)
        self._verified = verified

    @property
    def report(self):
        return json.loads(self.__saved)

    def explain(self):
        """Inspect checks, estimate and interval as a DataFrame. Holds still apply."""
        return inspection.review(self.report)

    @property
    def table(self):
        """Inspect the decision and calculations as pandas values. Use .explain() for rules."""
        return inspection.review_table(self.explain())

    @property
    def can_export(self):
        return not self._verified and self.report.get("handoff", {}).get("status") == "issued"

    def _card(self):
        r = self.report
        if "error" in r:
            return Card("Review stopped", "Check the inputs", r["error"],
                        "No estimate or receipt was issued. Correct the source before retrying.", caution=True)
        label = "Verified handoff · saved result" if self._verified else "Registered review"
        caution = r["decision_use"] != "review_only"
        summary = r["summary"]
        if "estimate" in r:
            est, ev = r["estimate"], r["evidence"]
            binary = ev["outcome_type"] == "binary"
            scale = 100 if binary else 1
            unit = (f"percentage points · {ev['outcome_col']}" if binary
                    else f"{ev['outcome_col']} per {ev['unit_col']}")
            title = f"{scale*est['effect']:+.5g} {unit}"
            summary = (f"{ev['contrast']['treated']} minus {ev['contrast']['control']} · 95% interval "
                       f"[{scale*est['ci_low']:+.5g}, {scale*est['ci_high']:+.5g}]. {summary}")
            if ev["minimum_effect"] is not None:
                summary += f" Planned minimum {scale*ev['minimum_effect']:.5g}."
        else:
            title = "Effect withheld"
        if r["findings"]:
            summary += " " + " ".join(f["evidence"] + " " + f["recommendation"] for f in r["findings"])
        if r["override"]:
            summary += " Analyst override declared. Decision on hold."
        if caution:
            label += " · hold"
        if self._verified:
            action = ("Plan, receipt and roster verified. No outcomes were replayed. "
                      "Keep all original holds and limitations.")
            code = ("saved.checks                    # Verified inputs and remaining gaps\n"
                    "saved.compare(replacement)      # Check values and order\n"
                    "saved.compare_pair(left, right) # Add by_arm=True for counts by arm\n"
                    "# summarize_deltas=True also checks distributions and offsetting changes\n")
            if "arm_summaries" in r:
                code += "saved.recalculate()             # Check aggregate arithmetic\n"
            code += "saved.replay(original)          # Recalculate every field"
        elif self.can_export:
            action = "Review the limits below. Export saves the receipt separately. A handoff never approves rollout."
            code = 'result.export("review.json")'
        else:
            action, code = "No handoff available. " + r["handoff"]["reason"], ""
        if "arm_summaries" in r and not caution and r["verdict"] == "valid" and not r["override"]:
            name = "saved" if self._verified else "result"
            code += f"\n# Known fixed fee per treated assignment? {name}.after_cost(fee)"
        name = "saved" if self._verified else "result"
        code = (f"{name}.table  # Decision and calculation\n{name}.explain()  # Full checks and rules"
                + ("\n" + code if code else ""))
        return Card(label, title, summary, action, code, caution=caution)

    def __str__(self):
        return "\n".join([str(self._card()), *self.report.get("limitations", [])])

    def __repr__(self):
        return str(self)

    def _repr_html_(self):
        card = self._card()._repr_html_()
        report = self.report
        if "error" in report:
            return card
        card += inspection.details(self.explain())
        limits = "".join(f"<li>{escape(text)}</li>" for text in report["limitations"])
        return (card + '<section style="font:14px/1.5 system-ui;color:#183541;background:white;'
                'padding:14px;border:1px solid #d3dedf;border-radius:12px;margin-top:8px;overflow-wrap:anywhere">'
                f'<b>Limits on interpretation</b><ul style="padding-left:20px">{limits}</ul>'
                '<details><summary style="cursor:pointer;color:#07655c;font-weight:650">'
                'Inspect the full review, assumptions and software versions</summary>'
                + experiment_html(report, include_handoff=False) + '</details></section>')
