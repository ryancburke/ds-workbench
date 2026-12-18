# Python with DS Workbench

Use the installed APIs review_update and investigate_revision for each delivery. The operator verifies the plan and the prior history. Retain the new checkpoint digest immediately after the update. The two optional exports are only for investigation.

```python
from ds_workbench import review_update, investigate_revision

cp = review_update(current, assignments=log, plan=plan, previous=history, **meta)
finding = investigate_revision(
    current, assignments=log, plan=plan, plan_sha256=meta["plan_sha256"],
    checkpoint=cp, checkpoint_sha256=cp["checkpoint_sha256"],
    review_export=review_copy, previous_export=prior_copy,
)
```

The finding is a JSON-compatible dictionary. Select only the requested fields for results.json. Its vs_review and vs_previous each contain candidate and by_arm alongside extra evidence. Write the entire finding for that experiment into evidence.json. The operator retains the plan, checkpoint and investigation digests separately. The installed verifier can check the record after exports expire.
