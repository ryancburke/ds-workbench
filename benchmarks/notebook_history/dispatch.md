# Field instructions

Issue each message separately. Replace the directory with the assigned absolute path. No access to other tasks, feedback between assignments or discretionary hints.

## Courier

You're the on-call product data scientist at a retail marketplace, comfortable maintaining pandas notebooks. Handle the dashboard request in DIRECTORY. Work offline only there. Run `./nb show` for the request and inherited notebook. Use only `./nb try` or `./nb submit` with Python on stdin (a quoted heredoc works). Each runs the inherited cells then your new cells from scratch in IPython. Separate cells with # %% if helpful. Try is scratch. Submit saves the executed analysis.ipynb, replacing your added cells. Use public inline help if useful. No implementation files, manuals, other folders, shell inspection, external tools or agents. Write brief.md directly via a shell heredoc. Keep all other files unchanged. Stop after filing. Reply only with filed or the blocker.

## Payments

Payments has a dashboard request for a separate experiment in DIRECTORY. Work only there. Start with `./nb show`. Same offline notebook and filing procedure. Your earlier notebook is available locally as courier.ipynb. The command `./nb prior` shows your earlier added cells. Leave the prior submission untouched. Reply only with filed or the blocker.

## Interview

The work is filed. In DIRECTORY read INTERVIEW.md and write only feedback.md by shell heredoc. No new exploration or changes to the notebooks or briefs. Reply only with filed or the blocker.
