# ruff: noqa: T201  # a command reports by printing
from pathlib import Path

from plankit.cli import output, params, session
from plankit.core.models import Status


def run(plan: int, status: Status, *, core: params.InjectedCore) -> None:
    """Move a plan of this project to another status, and print its new path.

    A move that is not allowed is refused, and the error names the allowed ones. A move to `done` or `cancelled`
    writes `closed` with today's date into the plan's header, and a move back removes it. A move to `approved`,
    `done`, or `cancelled`, and a move from `planning` to `new`, is committed at once, with the plan's uncommitted
    text. Any other move is committed only when the plan has no uncommitted change. A commit is pushed like one of
    `plankit commit`. Each status folder that is empty after the move is removed.

    Parameters
    ----------
    plan
        The number of the plan to move.
    status
        The status to move the plan to.
    core
        Injected by the launcher.

    """
    project_name = core.project_name_at(Path.cwd())
    report = core.move_plan(project_name, plan, status)
    print(report.plan_file)
    if report.commit is not None:
        output.print_commit(report.commit)
    elif report.changes_wait:
        print("Not committed: the plan's uncommitted changes wait until the user says to commit.")
    else:
        print("Nothing to commit")
    session.bind(core, project_name, plan)
