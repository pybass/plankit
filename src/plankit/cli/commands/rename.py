# ruff: noqa: T201  # a command reports by printing
from pathlib import Path

from plankit.cli import params


def run(task: int, /, slug: str, *, core: params.InjectedCore) -> None:
    """Change the topic in the file name of a task of this project, and print its new path.

    The number and the status stay. Nothing is committed: the next commit of the task takes the new name.

    Parameters
    ----------
    task
        The number of the task to rename.
    slug
        The new topic for the file name: lowercase words joined by hyphens.
    core
        Injected by the launcher.

    """
    print(core.rename_task(core.project_name_at(Path.cwd()), task, slug))
