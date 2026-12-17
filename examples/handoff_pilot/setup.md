# Prepare one private workstation

The supplied kit contains the tested DS Workbench development wheel and synthetic data. Use a disposable workspace under your team's access controls, outside Git, shared drives and production environments. The facilitator runs desk.py from the extracted kit. Never expose the master folder to participants.

Use CPython 3.12.12 for the study and two fresh environments. These commands assume macOS or Linux, the facilitator kit as the working directory and an approved network or local package cache for setup. An authorised internal mirror can be used. The wheel is included. Python and third-party wheels are not bundled. Do the installation before appointments. On Windows use the corresponding Scripts directory.

```bash
python3.12 -m venv .plain
python3.12 -m venv .tools
.plain/bin/python -m pip install pandas==3.0.6 numpy==2.5.4 scipy==1.18.0
.tools/bin/python -m pip install pandas==3.0.6 numpy==2.5.4 scipy==1.18.0
.tools/bin/python -m pip install --no-deps ./ds_workbench-0.3.0a2.dev0-py3-none-any.whl
.plain/bin/python -m pip check
.tools/bin/python -m pip check
.plain/bin/python -I -c "import pandas, numpy, scipy, importlib.util as u; assert u.find_spec('ds_workbench') is None"
.tools/bin/python -I -c "from ds_workbench import __version__, receipt_digest; assert __version__ == '0.3.0a2.dev0'"
.plain/bin/python desk.py verify
```

For notebook users install the same approved notebook or kernel dependencies in both environments before the checks. Confirm the interpreter in the editor. Save the Python and dependency versions privately. If the pins are unavailable, resolve the environment and repeat the dry run before recruiting. Never silently change just one arm.

Use separate isolated accounts or disposable machines for participants, with access only to their interpreter and current task. The virtual environments alone do not enforce isolation. Disable external assistance, history sync, network access and editor AI during work. Remote screen share, if used, should show just the exercise workspace with the approved meeting service outside it. Use a text viewer for notes. Do not execute code from a handoff. No work accounts, credentials or business data are needed.

## Rehearsal

Use a separate disposable extraction and two internal stand-ins, outside the participant pool. Run an author and review for each tool in schedule.csv. Try an intentionally missing receipt in a separate round. Confirm the timer, file permissions, ZIP extraction, plan and receipt channels, independent fit, blinded grading and a trial score. For unscheduled dry-run slots mark both roles missed. Never combine practice records with human results. If the cap or brief changes, freeze a new version before the first participant.

The standard-library facilitator commands use the folder containing desk.py. For instance, from the kit root run `.plain/bin/python desk.py seal T123` with an actual ticket from schedule.csv. The integrity check detects accidental edits to frozen materials. It cannot certify who provided them. Keep a separate, dated kit checksum and a protected copy of the original evidence.
