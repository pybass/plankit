# ruff: noqa: T201  # a command reports by printing
from pathlib import Path
from typing import Annotated

from cyclopts import Parameter

from plankit.cli import output, params


def run(*tasks: int, message: Annotated[str, Parameter(alias="-m")], core: params.InjectedCore) -> None:
    """Commit the changes in the numbered tasks of this project to the history of the task store.

    When the store has a remote, the history is then pushed to it. A failed push gives a warning and keeps the commit.

    Parameters
    ----------
    tasks
        Numbers of the tasks to commit. No other task is committed.
    message
        What changed, in a few words. The task numbers are put in front of it.
    core
        Injected by the launcher.

    """
    report = core.commit_tasks(core.project_name_at(Path.cwd()), tasks, message)
    if report is None:
        print("Nothing to commit")
        return
    output.print_commit(report)
