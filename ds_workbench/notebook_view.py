"""Self-contained notebook views. No JavaScript, kernel-specific imports or network requests."""
from html import escape
import json

from .report import experiment_html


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
            unit, scale = ("percentage points", 100) if binary else (ev["outcome_col"], 1)
            title = f"{scale*est['effect']:+.5g} {unit} per {ev['unit_col']}"
            if binary:
                title = f"{scale*est['effect']:+.5g} percentage points · {ev['outcome_col']}"
            summary = (f"{ev['contrast']['treated']} minus {ev['contrast']['control']} · 95% interval "
                       f"[{scale*est['ci_low']:+.5g}, {scale*est['ci_high']:+.5g}]. {summary}")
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
            code = "saved.compare(replacement)    # Check values and order\nsaved.replay(original)        # Recalculate every field"
        elif self.can_export:
            action = "Review the limits below. Export saves the receipt separately. A handoff never approves rollout."
            code = 'result.export("review.json")'
        else:
            action, code = "No handoff available. " + r["handoff"]["reason"], ""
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
        limits = "".join(f"<li>{escape(text)}</li>" for text in report["limitations"])
        return (card + '<section style="font:14px/1.5 system-ui;color:#183541;background:white;'
                'padding:14px;border:1px solid #d3dedf;border-radius:12px;margin-top:8px;overflow-wrap:anywhere">'
                f'<b>Limits on interpretation</b><ul style="padding-left:20px">{limits}</ul>'
                '<details><summary style="cursor:pointer;color:#07655c;font-weight:650">'
                'Inspect the full review, assumptions and software versions</summary>'
                + experiment_html(report, include_handoff=False) + '</details></section>')
