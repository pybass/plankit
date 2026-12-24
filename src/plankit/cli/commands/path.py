# ruff: noqa: T201  # a command reports by printing
from pathlib import Path

from plankit.cli import params, session


def run(task: int | None = None, /, *, core: params.InjectedCore) -> None:
    """Print the folder with this project's tasks, or the file of one task.

    For a task that was deleted, the command stops with an error that says so, with the reason of the deletion.

    Parameters
    ----------
    task
        The number of a task. With it, the path of that task's file is printed.
    core
        Injected by the launcher.

    """
    project_name = core.project_name_at(Path.cwd())
    if task is None:
        print(core.tasks_dir(project_name))
        return
    print(core.task_file(project_name, task))
    session.bind(core, project_name, task)
