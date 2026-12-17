"""Offline notebook entry point for a prespecified, fixed-horizon A/B test."""
import json
import platform

import numpy as np
import pandas as pd
import scipy

from . import __version__
from .core.experiment import review
from skills.result import SkillResult


def review_experiment(df, *, unit, treatment, outcome, treated_value, expected_treated_share,
                      outcome_type, minimum_effect=None, snapshot=None, expected_units=None, session=None):
    """Review one outcome per independent randomised unit, retaining missing outcomes.

    Pass the planned treatment share, an explicit treated label, and outcome_type
    ("binary" for 0/1 data or "continuous"). Optionally supply expected_units from
    an independent assignment log. Effects are in
    absolute outcome units. For binary outcomes, 0.01 means one percentage point.
    Optional minimum_effect is a prespecified minimum improvement (higher is better).
    Give snapshot a non-sensitive version identifier to record alongside the digest.
    Only an explicitly provided session can persist a result.
    """
    try:
        if session is not None and isinstance(df, pd.DataFrame):
            session.bind_frame(df)
        if isinstance(treated_value, np.generic):
            treated_value = treated_value.item()
        if not isinstance(treated_value, (str, int, float, bool)):
            raise ValueError("Specify the treated_value as a text, numeric or boolean label")
        data = review(df, unit=unit, treatment=treatment, outcome=outcome, treated_value=treated_value,
                      expected_treated_share=expected_treated_share, outcome_type=outcome_type,
                      minimum_effect=minimum_effect, snapshot=snapshot, expected_units=expected_units)
        ev = data["evidence"]
        data["parameters"] = dict(unit=unit, treatment=treatment, outcome=outcome, treated_value=treated_value,
                                  outcome_type=outcome_type, minimum_effect=ev["minimum_effect"], snapshot=snapshot,
                                  expected_units=ev["expected_units"],
                                  expected_treated_share=ev["sample_ratio"]["expected_treated_share"])
        data["versions"] = {"ds_workbench": __version__, "python": platform.python_version(),
                            "pandas": pd.__version__, "numpy": np.__version__, "scipy": scipy.__version__}
        json.dumps(data, allow_nan=False)
    except (TypeError, ValueError, KeyError, OverflowError) as exc:
        data = {"error": str(exc)}
    result = SkillResult(data, skill="causal_inference")
    if session is not None:
        session.register("causal_inference", result)
    return result
