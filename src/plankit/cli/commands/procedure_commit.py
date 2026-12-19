# ruff: noqa: T201  # a command reports by printing
from pathlib import Path
from typing import Annotated

from cyclopts import Parameter

from plankit.cli import output, params


def run(*procedures: int, message: Annotated[str, Parameter(alias="-m")], core: params.InjectedCore) -> None:
    """Commit the changes in the numbered procedures of this project to the history of the task store.

    The commit is pushed like one of `plankit commit`.

    Parameters
    ----------
    procedures
        Numbers of the procedures to commit. Nothing else is committed.
    message
        What changed, in a few words. The procedure numbers are put in front of it.
    core
        Injected by the launcher.

    """
    report = core.commit_procedures(core.project_name_at(Path.cwd()), procedures, message)
    if report is None:
        print("Nothing to commit")
        return
    output.print_commit(report)
