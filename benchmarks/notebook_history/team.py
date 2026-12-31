"""Operations' independent pandas rules with a source-only reader for the team's literal assignments.

    check = team.rules(key="shop", arm="arm", assigned="offer", required="owner_signoff")
    check = team.reopen("monthly.ipynb").replace(key="region", days=7, delay=1)
    result = check(df, ledger, now=extract, through=cutoff, evidence={"owner_signoff": signed})
    result["table"], result["blockers"], result["passed"]

Set days and delay to None together when timing is already confirmed.
To replace all approval names use check.replace(required=("owner_signoff", "finance")).
"""
import ast
import json
from pathlib import Path

if __package__:
    from benchmarks.check_reuse.team import rules
else:
    from team_rules import rules


def reopen(path, name=None):
    """Read literal team.rules(...) assignments without running a notebook. Use name for multiple definitions."""
    cells = json.loads(Path(path).read_text(encoding="utf-8"))["cells"]
    options = []
    aliases = set()
    functions = set()
    for cell in cells:
        if cell["cell_type"] != "code":
            continue
        tree = ast.parse("".join(cell["source"]))
        for stmt in tree.body:
            if isinstance(stmt, ast.Import):
                aliases.update(a.asname or a.name for a in stmt.names if a.name == "team")
            if isinstance(stmt, ast.ImportFrom) and stmt.module == "team" and not stmt.level:
                functions.update(a.asname or a.name for a in stmt.names if a.name == "rules")
            if not (isinstance(stmt, ast.Assign) and len(stmt.targets) == 1
                    and isinstance(stmt.targets[0], ast.Name) and isinstance(stmt.value, ast.Call)):
                continue
            target, call = stmt.targets[0].id, stmt.value
            if name is not None and target != name:
                continue
            func = call.func
            if ((isinstance(func, ast.Attribute) and func.attr == "rules"
                 and isinstance(func.value, ast.Name) and func.value.id in aliases)
                    or (isinstance(func, ast.Name) and func.id in functions)):
                args = {kw.arg: ast.literal_eval(kw.value) for kw in call.keywords}
                if call.args or None in args or len(call.keywords) != len(args):
                    raise ValueError("Use literal keyword arguments.")
                options.append(rules(**args))
    if len(options) != 1:
        raise ValueError("Select exactly one literal definition with team.reopen(path, name).")
    return options[0]
