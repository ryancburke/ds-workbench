## File contract

All inputs are fictional. Read `register.json` as the trusted record of the plans' SHA-256 digests. Plan hashes cover the parsed JSON object. The assignment hash covers sorted pairs of exact unit and arm strings. Both use the following encoding.

```python
hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=True,
                          separators=(",", ":"), allow_nan=False).encode("ascii")).hexdigest()
```

Files are UTF-8 CSVs with headers. Read unit and arm columns as strings, including leading zeroes and literal NA. In the outcome column only, empty, NA, NaN and null indicate missing data. Refer to the plan for column names, labels and thresholds. Run offline using only this folder and your assigned software. Keep all input files intact. Your script must run with a fresh out folder containing only review.py. Use paths relative to the working directory. Mention any concrete difficulty or workaround in the brief.
