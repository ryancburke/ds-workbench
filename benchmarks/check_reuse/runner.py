"""Text interface to real .ipynb cells. Only run code you trust, in an isolated offline environment."""
import hashlib
import json
from pathlib import Path
import re
import sys

TOOLS = {"ds_workbench.frames": {"audit_roster", "require_roster"},
         "ds_workbench.notebook": {"check_delivery"},
         "ds_workbench.pandas_checks": {"__call__"},
         "team": {"assess"},
         "team_pandas": {"delivery", "audit"},
         "ops": {"reconcile", "readiness"}}


def offline(event, args):
    if event in {"socket.connect", "socket.getaddrinfo", "socket.sendto"}:
        raise RuntimeError("Offline exercise")


def run(book, events):
    from IPython.core.interactiveshell import InteractiveShell
    from IPython.utils.capture import capture_output

    shell = InteractiveShell.instance()
    shell.colors = "nocolor"
    shell.displayhook.write_output_prompt = lambda: None

    def record(frame, event, arg):
        if event == "call":
            module, name = frame.f_globals.get("__name__"), frame.f_code.co_name
            if name in TOOLS.get(module, ()):
                events.append(name)
            if name == "margin" and getattr(shell.user_ns.get(name), "__code__", None) is frame.f_code:
                events.append(name)

    counter = 0
    for cell in book["cells"]:
        if cell["cell_type"] != "code":
            continue
        counter += 1
        with capture_output() as cap:
            sys.setprofile(record)
            try:
                result = shell.run_cell(cell["source"], store_history=False)
            finally:
                sys.setprofile(None)
        outputs = []
        for name, value in (("stdout", cap.stdout), ("stderr", cap.stderr)):
            if value:
                outputs.append(dict(output_type="stream", name=name, text=value))
                print(value, end="")
        for display in cap.outputs:
            # Preserve the text shown at the terminal. Do not retain active HTML.
            if "text/plain" in display.data:
                text = display.data["text/plain"]
                print(text)
                outputs.append(dict(output_type="display_data", metadata={}, data={"text/plain": text}))
        cell.update(execution_count=counter, outputs=outputs)
        if not result.success:
            return False
    return True


def main():
    sys.addaudithook(offline)
    action, = sys.argv[1:]
    if action not in {"show", "try", "submit", "replay"}:
        raise ValueError("Choose show, try or submit.")
    book = json.loads(Path("dashboard.ipynb").read_text())
    target = Path("analysis.ipynb")
    if action == "show":
        for cell in book["cells"]:
            print(cell["source"] + "\n")
        return
    if action == "replay":
        saved = json.loads(target.read_text())
        extra = saved["cells"][len(book["cells"]):]
        source = "\n# %%\n".join(c["source"] for c in extra)
    else:
        source = sys.stdin.read().strip()
        extra = [dict(id=f"analysis-{i}", cell_type="code", metadata={}, source=s.strip())
                 for i, s in enumerate(re.split(r"(?m)^[ \t]*# %%[ \t]*$", source)) if s.strip()]
    if not extra:
        raise ValueError("Supply at least one cell.")
    book["cells"].extend(extra)
    calls = []
    ok = run(book, calls)
    content = json.dumps(book, ensure_ascii=False, indent=1)+"\n"
    if ok and action == "submit":
        target.write_text(content)
    if action == "replay":
        # Text representations of unordered objects may differ on other hosts.
        print(json.dumps(dict(ok=ok, calls=calls, exact=content == target.read_text())))
    else:
        event = dict(action=action, ok=ok, calls=calls, sha256=hashlib.sha256(source.encode()).hexdigest())
        with Path("activity.jsonl").open("a") as log:
            log.write(json.dumps(event)+"\n")
    if not ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
