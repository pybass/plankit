# ruff: noqa: T201  # a command reports by printing
from pathlib import Path

from plankit.cli import output, params


def run(task: int, /, *, reason: str | None = None, core: params.InjectedCore) -> None:
    """Delete a finding or a task of this project, and commit the deletion.

    Only a finding in `inbox/`, or a task in `new/`, `planning/`, or `paused/`, can be deleted. Its uncommitted text
    is committed first, so the history of the task store keeps it. Its number is never given again, and it is removed
    from the `refs` of every task outside `closed/`. The command names these tasks and commits each of them with the
    deletion, except one that had uncommitted changes. Later `plankit path` says for the number that the task was
    deleted, with the reason. The commits are pushed like one of `plankit commit`.

    Parameters
    ----------
    task
        The number of the finding or the task to delete.
    reason
        Why it is deleted, in one line. The message of the commit keeps it.
    core
        Injected by the launcher.

    """
    report = core.delete_task(core.project_name_at(Path.cwd()), task, reason=reason)
    if report.commit is None:
        print("Nothing to commit")
    else:
        output.print_commit(report.commit)
    if report.refs_removed:
        tasks = "task" if len(report.refs_removed) == 1 else "tasks"
        print(f"Removed {task} from the refs of {tasks} {', '.join(map(str, report.refs_removed))}.")
    if report.refs_wait:
        tasks = "task" if len(report.refs_wait) == 1 else "tasks"
        print(
            f"Not committed: the new refs of {tasks} {', '.join(map(str, report.refs_wait))}. "
            "Uncommitted changes were there before, so all of them wait until the user says to commit."
        )
