# ruff: noqa: T201  # a command reports by printing
from pathlib import Path

from plankit.cli import params


def run(slug: str, *, core: params.InjectedCore) -> None:
    """Create a task file for this project in `new/` under the next free number, and print its path.

    The file holds only the header with today's date. Nothing is committed.

    Parameters
    ----------
    slug
        The topic for the file name: lowercase words joined by hyphens.
    core
        Injected by the launcher.

    """
    print(core.create_task(core.project_name_at(Path.cwd()), slug))
