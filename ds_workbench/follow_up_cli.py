"""Local command for registering, updating and replaying a follow-up series."""
import argparse
import json
from pathlib import Path

from .cli import INPUT_ERRORS, _design, _load, _read_json, _write
from .core.protocol import AssignmentError, canonical, protocol_digest
from .follow_up import _validate, register_follow_up, review_update, verify_update
from .revisions import investigate_revision, verify_investigation


def _parser():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    register = commands.add_parser("register", help="Freeze a timed assignment log before seeing outcomes.")
    register.add_argument("assignments", type=Path)
    register.add_argument("--experiment-id", required=True)
    register.add_argument("--assignment-snapshot", required=True)
    register.add_argument("--window-days", type=int, required=True)
    register.add_argument("--lag-days", type=int, default=0)
    register.add_argument("--metric-unit", help="Outcome unit, such as USD or conversion. Supply with precision.")
    register.add_argument("--decimal-places", type=int, help="Exact decimal precision. Use 0 for binary events.")
    register.add_argument("--json", type=Path, required=True)
    _design(register, required=True)
    for name in ("update", "check"):
        cmd = commands.add_parser(name, help="Record a new delivery." if name == "update"
                                  else "Reproduce a saved checkpoint from its original inputs.")
        cmd.add_argument("delivery", type=Path)
        cmd.add_argument("--assignments", type=Path, required=True)
        cmd.add_argument("--plan", type=Path, required=True)
        cmd.add_argument("--plan-sha256", required=True)
        cmd.add_argument("--head-sha256", required=True, help="Prior checkpoint pin or initial plan pin.")
        cmd.add_argument("--previous", type=Path, help="Predecessor checkpoint, except on the first update.")
        if name == "update":
            cmd.add_argument("--as-of", required=True)
            cmd.add_argument("--complete-through", required=True)
            cmd.add_argument("--json", type=Path, required=True)
            cmd.add_argument("--html", type=Path)
        else:
            cmd.add_argument("--checkpoint", type=Path, required=True)
            cmd.add_argument("--checkpoint-sha256", required=True)
    investigate = commands.add_parser("investigate", help="Measure changes without advancing the history.")
    investigate.add_argument("delivery", type=Path)
    investigate.add_argument("--assignments", type=Path, required=True)
    investigate.add_argument("--plan", type=Path, required=True)
    investigate.add_argument("--checkpoint", type=Path, required=True)
    investigate.add_argument("--review-export", type=Path, help="Proposed first reviewed export.")
    investigate.add_argument("--previous-export", type=Path, help="Proposed preceding delivery.")
    investigate.add_argument("--json", type=Path, required=True)
    investigate.add_argument("--html", type=Path)
    verify = commands.add_parser("verify-investigation", help="Verify saved findings after CSVs expire.")
    verify.add_argument("record", type=Path)
    verify.add_argument("--investigation-sha256", required=True)
    for cmd in (investigate, verify):
        cmd.add_argument("--plan-sha256", required=True)
        cmd.add_argument("--checkpoint-sha256", required=True)
    return parser


def _save(path, record):
    _write(path, json.dumps(record, sort_keys=True, indent=2, allow_nan=False) + "\n")


def _check_outputs(args):
    if (args.json.exists() or (args.html and (args.html.exists()
            or args.html.resolve() == args.json.resolve()))):
        raise ValueError("Choose new output paths.")


def _outputs(args, result):
    if args.html:
        _write(args.html, '<!doctype html><meta charset="utf-8"><meta name="viewport" '
               'content="width=device-width, initial-scale=1"><title>Follow-up</title>' + result._repr_html_())
    _save(args.json, result)


def main(argv=None):
    args = _parser().parse_args(argv)
    try:
        if args.command == "register":
            options = {k: v for k, v in vars(args).items() if k not in ("assignments", "command", "json")}
            plan = register_follow_up(_load(args.assignments, options, log=True, timed=True), **options)
            _save(args.json, plan)
            print(protocol_digest(plan))
            return 0

        if args.command == "verify-investigation":
            result = verify_investigation(_read_json(args.record), plan_sha256=args.plan_sha256,
                                          checkpoint_sha256=args.checkpoint_sha256,
                                          investigation_sha256=args.investigation_sha256)
            print("Verified saved investigation. Original holds still apply.")
            print(result)
            return 0

        plan = _read_json(args.plan)
        protocol = _validate(plan, args.plan_sha256)
        if args.command == "investigate":
            _check_outputs(args)
            result = investigate_revision(
                _load(args.delivery, protocol, raw=True),
                assignments=_load(args.assignments, protocol, log=True, timed=True),
                plan=plan, plan_sha256=args.plan_sha256, checkpoint=_read_json(args.checkpoint),
                checkpoint_sha256=args.checkpoint_sha256,
                review_export=_load(args.review_export, protocol, raw=True) if args.review_export else None,
                previous_export=_load(args.previous_export, protocol, raw=True) if args.previous_export else None)
            _outputs(args, result)
            print(result["investigation_sha256"])
            return int(result.attention)
        prior = _read_json(args.previous) if args.previous else None
        if args.command == "check":
            saved = _read_json(args.checkpoint)
            verify_update(saved, plan_sha256=args.plan_sha256, head_sha256=args.checkpoint_sha256)
            if args.head_sha256 != saved["previous_sha256"]:
                raise ValueError("Supply the original predecessor.")
            now, through = saved["as_of"], saved["complete_through"]
        else:
            now, through = args.as_of, args.complete_through
            _check_outputs(args)
        result = review_update(_load(args.delivery, protocol, raw=True),
                               assignments=_load(args.assignments, protocol, log=True, timed=True),
                               plan=plan, plan_sha256=args.plan_sha256, previous=prior,
                               head_sha256=args.head_sha256, as_of=now, complete_through=through)
        if args.command == "check":
            if canonical(result) != canonical(saved):
                print("Checkpoint differs. Preserve the originals and reconcile the delivery and runtime.")
                return 3
            print("Reproduced checkpoint. All holds still apply.")
            return 0
        _outputs(args, result)
        print(result["checkpoint_sha256"])
        return int(result["status"] in ("pending", "revision") or result["first_review"]["verdict"] != "valid")
    except AssignmentError as error:
        print(json.dumps(error.as_invalid(), sort_keys=True))
    except INPUT_ERRORS as error:
        # Never echo parser text, filenames or input values.
        safe = str(error) if type(error) is ValueError else "Check input files and output destinations."
        print(json.dumps(dict(status="invalid", summary=safe)))
    return 2
