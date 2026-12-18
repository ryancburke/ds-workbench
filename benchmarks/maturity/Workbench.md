# Python with DS Workbench

Use the installed follow-up API and the common support module. Import by name. The operator has already independently pinned plan.json and your previous state in support.load(). In this controlled exercise the plan digest and head can therefore be taken from those verified objects.

```python
from ds_workbench import protocol_digest, review_update

pin = protocol_digest(plan)
head = previous["checkpoint_sha256"] if previous is not None else pin
checkpoint = review_update(frame, assignments=log, plan=plan, plan_sha256=pin,
                           previous=previous, head_sha256=head,
                           as_of=as_of, complete_through=complete_through)
```

The checkpoint is a JSON-compatible dictionary suitable for state.json. It contains status, counts, newly_mature, prior_mature_changed, order_changed, matches_review and summary. Each accepted update becomes the immediate predecessor. A ValueError indicates invalid input. The first complete checkpoint has review with the registered verdict and, if estimated, estimate containing effect, ci_low and ci_high. Both cases have balanced independent arms, no allocation alerts and one prespecified outcome. Continuous outcomes use Welch intervals, binary outcomes use Newcombe risk difference intervals. A stored digest cannot identify specific edits.
