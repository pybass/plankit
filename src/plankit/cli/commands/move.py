# ruff: noqa: T201  # a command reports by printing
from pathlib import Path

from plankit.cli import output, params, session
from plankit.core.models import Status


def run(task: int, status: Status, *, core: params.InjectedCore) -> None:
    """Move a task of this project to another status, and print its new path.

    A move that is not allowed is refused, and the error names the allowed ones. A task with open questions cannot
    move from `planning` to `approved`. A move to `done` or `cancelled`
    writes `closed` with today's date into the task's header, and a move back removes it. A move out of `paused`
    removes the `paused` line, the reason of the pause, from the header. A move to `approved`, `paused`, `done`, or
    `cancelled`, and a move to `new` from `planning` or `inbox`, is committed at once, with the task's uncommitted
    text. Any other move is committed only when the task has no uncommitted change. A commit is pushed like one of
    `plankit commit`. Each status folder that is empty after the move is removed.

    Parameters
    ----------
    task
        The number of the task to move.
    status
        The status to move the task to.
    core
        Injected by the launcher.

    """
    project_name = core.project_name_at(Path.cwd())
    report = core.move_task(project_name, task, status)
    print(report.task_file)
    if report.commit is not None:
        output.print_commit(report.commit)
    elif report.changes_wait:
        print("Not committed: the task's uncommitted changes wait until the user says to commit.")
    else:
        print("Nothing to commit")
    session.bind(core, project_name, task)
