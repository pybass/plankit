# ruff: noqa: T201  # a command reports by printing
from pathlib import Path

from plankit.cli import output, params


def run(task: int, *, core: params.InjectedCore) -> None:
    """Delete a finding from this project's inbox, and commit the deletion.

    Only a finding in `inbox/` can be deleted. Its uncommitted text is committed first, so the history of the task
    store keeps it. Its number is never given again. The commits are pushed like one of `plankit commit`.

    Parameters
    ----------
    task
        The number of the finding to delete.
    core
        Injected by the launcher.

    """
    report = core.delete_finding(core.project_name_at(Path.cwd()), task)
    if report is None:
        print("Nothing to commit")
        return
    output.print_commit(report)
