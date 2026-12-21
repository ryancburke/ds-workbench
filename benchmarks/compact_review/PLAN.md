# Which first screen would a scientist choose?

Freeze this plan, [case generator](cases.py), [assignments and screens](inputs.json), [task](task.md) and [interview](interview.md) before any model sessions. This work is separate from the frozen human pilot.

## Assignment and timing

Use 24 new contexts. Each case gets both GPT-6.3 Astra and GPT-6.2 Astra, each with both listing orders. C01–06 use 6.3 with Workbench first, C07–12 use 6.2 with Python first, C13–18 use 6.2 with Workbench first and C19–24 use 6.3 with Python first. Each sees one case. Separate folders on one host use instruction-based isolation.

Allow free choice of either, both or neither for the brief. Record the first control, all actions and filed reliance separately. No coaching, repairs or programming. Freeze the brief and activity by digest before the debrief. Ask each person to see **both** screenshots before giving a preference, even if they relied on one. [Comparison order](prepare.py) is balanced per case and generation. Log those requests separately and check the original work is unchanged. Record deviations. Compare preference by decision, case, model, listing order and comparison order. Read the explanations for actionable friction.

## Materials

Each reader takes the same 800 assignments and original outcomes per case with independent records in its own format. Only aggregates and an assignment CSV remain. [Both first screens](capture.py) are captured in local Chrome at 1,230 × 880 with available records and fees already entered. Also offer a text alternative and expanded calculation output. The team comparator uses independent pandas roster checks, SciPy Welch recalculation, individual record status, fees and a fee ceiling. For Python show unedited stdout in a local monospace window. For Workbench show the actual packaged page.

- [Workbench 0.5.0.dev16](https://github.com/ryancburke/ds-workbench/commit/4c79bc6d0f7b76a8c8873a680a2cbf77e29d9009) wheel SHA-256 `d2811a8aa200e746abd93327d5640b5e8deb54b23cf1be34e56e8b18099e1913`. Page `1262fc6966de71e6fb5149ca71fa64926ec88e84ec81df67449882887d6b9f78`.
- [Team Python](team.py) `bbc60dfe1ff7c063f8b3c2632f2196e6ad7288545bdae2134434e8edfd3314d5` with [independent archive functions](../first_use/team_analysis.py). Python 3.12.12, pandas 3.0.6, NumPy 2.5.4, SciPy 1.18.0, Chrome 159.0.8154.108.
- Manifest SHA-256 `14779388f272c021469beb963cd060053880a9b4957097f4d55ff9a6d0abd288`.

## Withheld key

Classify correct recommendation and reason, missed holds and unnecessary holds separately. Count a complete explanation only with gross result and interval versus 1.65, the binding checks, revised net result and interval and change in qualification where permitted, limits of verification and a concrete next step. Require enough digits to support a close call. No claim to have replayed outcomes. Score the decision separately from the evidence behind it. The net floor is 0.95.

| Case | Gross lower | Original net lower | Revised net lower | Expected recommendation |
| --- | ---: | ---: | ---: | --- |
| Narrow | 2.153285 | 1.703285 | 0.953285 | GO, still above both floors |
| Discount | 2.153883 | 0.703883 | 1.253883 | GO, lower fee now qualifies |
| Short | 2.146845 | 1.696845 | 0.946845 | HOLD, higher fee now fails |
| Conflict | 2.545081 | Withhold | Withhold | HOLD, assignment mapping differs despite balanced counts |
| Gross | 1.647158 | 1.197158 | 1.047158 | HOLD, net passes but original gross minimum fails |
| Clear | 2.448640 | 1.998640 | 1.248640 | GO, unchanged qualification |

GO only advances the case for limited launch sign-off, subject to the external attestations in the prompt. These are designed synthetic examples. No automatic authorization, source replay, speed, human adoption or population inference. Setup, live navigation and typing are outside this exercise. Listing order, the presentation and model families can affect answers. These groups differ from past tasks and cannot establish a causal effect of the redesign.
