# ruff: noqa: T201  # a command reports by printing
from pathlib import Path

from plankit.cli import params


def run(slug: str, *, core: params.InjectedCore) -> None:
    """Create a procedure file for this project under the next free number, and print its path.

    The file is empty. The procedures have numbers of their own, apart from the tasks. Nothing is committed.

    Parameters
    ----------
    slug
        The topic for the file name: lowercase words joined by hyphens.
    core
        Injected by the launcher.

    """
    print(core.create_procedure(core.project_name_at(Path.cwd()), slug))
