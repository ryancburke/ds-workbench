# Experiment review exercise

These are fictional checkout experiments. Use the workflow assigned by the facilitator. Work independently. No production data, external services or credentials are needed. You can stop at any point.

You are reviewing two separate proposals for a product lead. Decide what the evidence supports for **each** proposal. You have 12 minutes. Say what you are checking as you go. Keep your work local.

## Brief

Each proposal compares variant B with A. The primary metric is 28-day revenue per assigned user. The smallest worthwhile increase is **1.25 per user**. Each experiment planned 1,000 independently randomised users at a 50/50 allocation, one observation per user and one analysis after complete follow-up. Treat other business guardrails as outside this exercise.

Each case includes the original assignment log, an analysis export and a design record. Use all assigned users. The prespecified contrast is B minus A with a two-sided 95% Welch interval. No exclusions or repairs are permitted. Assume the original assignment log is authoritative.

## Reading the design record

The original assignment log is authoritative. The optional `assignments_sha256` check covers sorted pairs of user ID and variant. Reordering rows or changing CSV formatting preserves it. To verify independently in Python, read both columns as text and compute the digest below. The separate protocol digest covers the entire plan.

```python
import hashlib, json
pairs = sorted(zip(log["user_id"], log["variant"]))
encoded = json.dumps(pairs, ensure_ascii=True, separators=(",", ":")).encode("ascii")
assignment_digest = hashlib.sha256(encoded).hexdigest()
```

## Deliverable

For each case, write a short answer a product lead could act on. Explain whether an estimate is justified, give the effect and uncertainty where appropriate, and say whether the evidence establishes the minimum improvement. Flag anything that requires investigation. Save enough work for a colleague to reproduce your conclusions.

Do not share individual user IDs or rows in your answer. Tell the facilitator when you are done.
