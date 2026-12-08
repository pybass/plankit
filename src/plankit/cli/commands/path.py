# ruff: noqa: T201  # a command reports by printing
from pathlib import Path

from plankit.cli import params, session


def run(plan: int | None = None, *, core: params.InjectedCore) -> None:
    """Print the folder with this project's plans, or the file of one plan.

    Parameters
    ----------
    plan
        The number of a plan. With it, the path of that plan's file is printed.
    core
        Injected by the launcher.

    """
    project_name = core.project_name_at(Path.cwd())
    if plan is None:
        print(core.plans_dir(project_name))
        return
    print(core.plan_file(project_name, plan))
    session.bind(core, project_name, plan)
