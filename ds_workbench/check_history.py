"""Find explicitly defined checks without running a notebook or trusting its output."""
import ast
from collections import Counter
from dataclasses import asdict, dataclass
from html import escape
import json
from pathlib import Path

import pandas as pd

from ._review_io import _read_json
from .pandas_checks import PandasChecks, checks

_SCHEMA = "ds-workbench.pandas-checks.v1"
_FIELDS = frozenset(PandasChecks.__dataclass_fields__)
_LIMIT = 32 * 1024 * 1024
_HELP = "Use a top-level name = ds.checks(...) with literal settings, or call check.save('rules.json') in the original notebook."


def save_checks(rule, path):
    from .notebook import _publish

    path = Path(path)
    if path.suffix.lower() != ".json":
        raise ValueError("Choose a .json filename for the reusable settings.")
    payload = {"schema": _SCHEMA, "settings": asdict(rule)}
    data = (json.dumps(payload, indent=2, sort_keys=True) + "\n").encode()
    if len(data) > _LIMIT:
        raise ValueError("The settings exceed the 32 MiB limit.")
    _publish(path, data)
    return path


@dataclass(frozen=True)
class _Entry:
    name: str
    cell: int | None
    rule: PandasChecks


def _literal(node):
    if isinstance(node, ast.Constant) and type(node.value) in (str, int, type(None)):
        return node.value
    if isinstance(node, (ast.List, ast.Tuple)) and all(
            isinstance(elt, ast.Constant) and type(elt.value) is str for elt in node.elts):
        return tuple(elt.value for elt in node.elts)
    raise ValueError("Settings must be literal values.")


def _definition(call, imports, known):
    """Recognize only direct imports and replacements on a previously seen definition."""
    func = call.func
    if isinstance(func, ast.Name) and imports.get(func.id) == "checks":
        make = checks
    elif isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
        key = func.value.id
        if func.attr == "checks" and imports.get(key) == "ds_workbench":
            make = checks
        elif func.attr == "replace" and key in known:
            make = known[key].replace
        else:
            return None
    else:
        return None
    allowed = _FIELDS if make is checks else _FIELDS | {"also_require"}
    if call.args or any(k.arg not in allowed for k in call.keywords):
        raise ValueError("Unsupported settings.")
    args = {k.arg: _literal(k.value) for k in call.keywords}
    if len(args) != len(call.keywords):
        raise ValueError("Duplicate settings.")
    return make(**args)


def _definitions(cells):
    found, skipped = [], set()
    imports, known = {}, {}
    for number, cell in enumerate(cells, start=1):
        if not isinstance(cell, dict) or cell.get("cell_type") not in {"code", "markdown", "raw"}:
            raise ValueError(f"Invalid notebook cell {number}.")
        if cell["cell_type"] != "code":
            continue
        source = cell.get("source")
        if isinstance(source, list) and all(isinstance(s, str) for s in source):
            source = "".join(source)
        if not isinstance(source, str):
            raise ValueError(f"Cannot read the source of cell {number}.")
        try:
            if len(source) > 256_000:
                raise ValueError
            statements = ast.parse(source).body
        except (ValueError, SyntaxError, RecursionError, OverflowError):
            skipped.add(number)
            known.clear()
            imports.clear()
            continue
        for stmt in statements:
            if isinstance(stmt, (ast.Import, ast.ImportFrom)):
                for alias in stmt.names:
                    key = alias.asname or alias.name.split(".")[0]
                    if key == "*":
                        imports.clear()
                        known.clear()
                        continue
                    imports.pop(key, None)
                    known.pop(key, None)
                    if isinstance(stmt, ast.Import) and alias.name == "ds_workbench":
                        imports[key] = "ds_workbench"
                    elif (isinstance(stmt, ast.ImportFrom) and not stmt.level
                          and stmt.module == "ds_workbench" and alias.name == "checks"):
                        imports[key] = "checks"
                continue

            name, rule = None, None
            if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name):
                name = stmt.targets[0].id
            elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
                name = stmt.target.id
            if name and isinstance(stmt.value, ast.Call):
                try:
                    rule = _definition(stmt.value, imports, known)
                except (TypeError, ValueError):
                    skipped.add(number)
            # Do not resolve a replacement through a reassigned or conditional name.
            written = {n.id for n in ast.walk(stmt)
                       if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del))}
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                written.add(stmt.name)
            for key in written:
                imports.pop(key, None)
                if known.pop(key, None) is not None and (rule is None or name != key):
                    skipped.add(number)
            if rule is not None:
                found.append(_Entry(name, number, rule))
                known[name] = rule
    return tuple(found), tuple(sorted(skipped))


def _settings(data):
    settings = data.get("settings")
    if (set(data) != {"schema", "settings"} or data.get("schema") != _SCHEMA
            or not isinstance(settings, dict) or set(settings) != _FIELDS
            or not isinstance(settings["required"], list)):
        raise ValueError("Expected a complete Workbench check saved with check.save(...).")
    return (_Entry("check", None, checks(**settings)),), ()


def open_checks(path):
    """Inspect saved settings in a local .ipynb or a check.save(...) JSON file.

    Reads source in file order. No cells are run. Results, variables, approvals,
    and input paths are never used. These are candidate settings, not execution history.
    Review the names and assumptions against the new experiment.

        past = ds.open_checks("courier.ipynb")
        past  # Show names, cell numbers and rules
        check = past.use("daily", unit="outlet", window_days=5, lag_days=1, also_require="finance")
        check  # Show the call with empty evidence for the next file

    Recognizes top-level, literal ds.checks(...) and name.replace(...) assignments
    after importing ds_workbench. For dynamic definitions, save the live rule
    explicitly with check.save("daily.json"), then ds.open_checks("daily.json").use().
    """
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix not in {".json", ".ipynb"}:
        raise ValueError("Choose a .ipynb notebook or a .json file created by check.save().")
    if not path.is_file() or path.is_symlink() or path.stat().st_size > _LIMIT:
        raise ValueError("Choose a regular local notebook or settings file up to 32 MiB.")
    try:
        data = _read_json(path)
        if suffix == ".json":
            entries, skipped = _settings(data)
        else:
            if data.get("nbformat") != 4 or not isinstance(data.get("cells"), list):
                raise ValueError("Expected a version 4 notebook.")
            entries, skipped = _definitions(data["cells"])
    except (RecursionError, UnicodeError, json.JSONDecodeError):
        raise ValueError("Could not read the file. Choose a valid UTF-8 notebook or check JSON.") from None
    if not entries:
        raise ValueError("No reusable Workbench definitions found. " + _HELP)
    return PastChecks(entries, skipped)


@dataclass(frozen=True, repr=False)
class PastChecks:
    """A read-only selection of settings. Nothing here records which cells ran."""

    _entries: tuple[_Entry, ...]
    skipped_cells: tuple[int, ...]

    @property
    def table(self):
        """One row per definition. Cell numbers start at one and include Markdown."""
        return pd.DataFrame([dict(name=e.name, cell=e.cell, **asdict(e.rule)) for e in self._entries], dtype=object)

    def use(self, name=None, *, cell=None, also_require=(), **changes):
        """Select one definition. Retain the old requirements and add any new ones.

        For one definition, choose the settings you want to change.

            check = past.use(unit="outlet", window_days=5, lag_days=1, also_require="finance")

        For several definitions, choose by name and cell with past.use("daily", cell=4).
        Add timing with window_days and lag_days. Pass both as None to remove it
        after independent confirmation. Add approvals with also_require="finance".
        Use .replace(required=...) separately to explicitly replace the entire list.
        """
        if cell is not None and (type(cell) is not int or cell < 1):
            raise ValueError("Use a positive cell number from past.table.")
        matches = [e for e in self._entries if (name is None or e.name == name)
                   and (cell is None or e.cell == cell)]
        if len(matches) != 1 or (self.skipped_cells and cell is None):
            raise ValueError("Choose one definition with past.use('name', cell=number) from past.table. "
                             "For same-cell duplicates or computed settings, save the live check as JSON.")
        if "required" in changes:
            raise ValueError("Use also_require to add requirements, or .use().replace(required=...) to replace them.")
        return matches[0].rule.replace(also_require=also_require, **changes)

    def _lines(self):
        for entry in self._entries:
            rule = entry.rule
            location = f" · cell {entry.cell}" if entry.cell else " · saved settings"
            clock = ("Timing off" if rule.window_days is None else
                     f"{rule.window_days}d window + {rule.lag_days}d delay")
            yield (entry.name + location, f"ID {rule.unit} · {rule.treatment} matched to "
                   f"{rule.assigned_treatment or rule.treatment}",
                   f"{clock} · Requires {', '.join(rule.required) or 'no flags'}")

    def _example(self):
        lines = []
        if self.skipped_cells:
            skipped = ", ".join(map(str, self.skipped_cells))
            lines.append(f"# Review skipped or reassigned settings in cells {skipped}.")
        if len(self._entries) == 1 and not self.skipped_cells:
            lines.append("check = past.use()")
        else:
            lines.append("# Choose one definition. Uncomment its line.")
            locations = Counter((e.name, e.cell) for e in self._entries)
            for (name, cell), count in locations.items():
                if count == 1:
                    lines.append(f"# check = past.use({name!r}, cell={cell})")
                else:
                    lines.append(f"# {name} has multiple definitions in cell {cell}. Save the live rule as JSON.")
        lines.extend(["# Change only what you need. For example, to keep old flags and add one:",
                      "# check = check.replace(unit='new_id', window_days=5, lag_days=1, also_require='finance')",
                      "check  # Show a call for fresh data and approvals"])
        return "\n".join(lines)

    def __repr__(self):
        body = "\n".join(f"{name}\n  {cols}\n  {rules}" for name, cols, rules in self._lines())
        return "Saved definitions · no cells run\n" + body + "\n\n" + self._example()

    def _repr_html_(self):
        rows = "".join(f'<div style="border-top:1px solid #d5e0dc;padding:12px 0">'
                       f'<b>{escape(name)}</b><br>{escape(cols)}<br>{escape(rules)}</div>'
                       for name, cols, rules in self._lines())
        return ('<section style="font:14px/1.55 system-ui;color:#183541;background:white;'
                'border:1px solid #d3dedf;border-radius:12px;padding:18px;overflow-wrap:anywhere">'
                '<b style="color:#07655c">DS WORKBENCH &nbsp; / &nbsp; SAVED CHECKS</b>'
                '<p>Definitions only. No cells were run. Confirm which rules apply today.</p>'
                + rows + '<pre style="white-space:pre-wrap;overflow-wrap:anywhere;background:#eef6f4;'
                'color:#193642;padding:12px;border-radius:8px;margin:0"><code>'
                + escape(self._example()) + '</code></pre></section>')
