# ruff: noqa: T201  # a command reports by printing
from pathlib import Path
from typing import Annotated

from cyclopts import Parameter

from plankit.cli import output, params


def run(*plans: int, message: Annotated[str, Parameter(alias="-m")], core: params.InjectedCore) -> None:
    """Commit the changes in the numbered plans of this project to the history of the plan store.

    When the store has a remote, the history is then pushed to it. A failed push gives a warning and keeps the commit.

    Parameters
    ----------
    plans
        Numbers of the plans to commit. No other plan is committed.
    message
        What changed, in a few words. The plan numbers are put in front of it.
    core
        Injected by the launcher.

    """
    report = core.commit_plans(core.project_name_at(Path.cwd()), plans, message)
    if report is None:
        print("Nothing to commit")
        return
    output.print_commit(report)
