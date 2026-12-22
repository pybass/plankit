# ruff: noqa: T201  # a command reports by printing
from pathlib import Path
from typing import Annotated

from cyclopts import Parameter

from plankit.cli import output, params


def run(*, message: Annotated[str, Parameter(alias="-m")], core: params.InjectedCore) -> None:
    """Commit the user's rules for this project to the history of the task store: the whole file, also another session's rule.

    The commit is pushed like one of `plankit commit`.

    Parameters
    ----------
    message
        What changed, in a few words.
    core
        Injected by the launcher.

    """
    report = core.commit_entries(core.project_name_at(Path.cwd()), "rules", message)
    if report is None:
        print("Nothing to commit")
        return
    output.print_commit(report)
