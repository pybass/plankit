# ruff: noqa: T201  # a command reports by printing
from pathlib import Path
from typing import Annotated

from cyclopts import Parameter

from plankit.cli import output, params
from plankit.core.models import Entries


# negative="": cyclopts would add flags such as `--no-rules` and `--empty-procedure`, which say nothing here.
# metavar: cyclopts would show `INT...`, but the option takes one number, and a second one would be a task.
def run(
    *tasks: int,
    procedure: Annotated[tuple[int, ...], Parameter(negative="", metavar="INT")] = (),
    rejected: Annotated[bool, Parameter(negative="")] = False,
    rules: Annotated[bool, Parameter(negative="")] = False,
    message: Annotated[str, Parameter(alias="-m")],
    core: params.InjectedCore,
) -> None:
    """Commit the changes in the named records of this project to the history of the task store, in one commit.

    When the store has a remote, the history is then pushed to it. A failed push gives a warning and keeps the commit.

    Parameters
    ----------
    tasks
        Numbers of the tasks to commit. No other task is committed.
    procedure
        Number of a procedure to commit. Repeat the option for each procedure.
    rejected
        Commit the rejected ideas: the whole file, also another session's entry.
    rules
        Commit the rules: the whole file, also another session's rule.
    message
        What changed, in a few words. The names of the changed records are put in front of it.
    core
        Injected by the launcher.

    """
    entries: list[Entries] = []
    if rejected:
        entries.append("rejected")
    if rules:
        entries.append("rules")
    report = core.commit(core.project_name_at(Path.cwd()), message, tasks=tasks, procedures=procedure, entries=entries)
    if report is None:
        print("Nothing to commit")
        return
    output.print_commit(report)
