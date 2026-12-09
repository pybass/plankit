# ruff: noqa: T201  # a command reports by printing
from pathlib import Path
from typing import Annotated

from cyclopts import Parameter

from plankit.cli import params


# negative="": cyclopts would add a `--no-inbox` flag, which says nothing here.
def run(slug: str, *, inbox: Annotated[bool, Parameter(negative="")] = False, core: params.InjectedCore) -> None:
    """Create a task file for this project in `new/` under the next free number, and print its path.

    The file holds only the header with today's date. Nothing is committed.

    Parameters
    ----------
    slug
        The topic for the file name: lowercase words joined by hyphens.
    inbox
        Create a finding in `inbox/` instead: a problem an agent noticed, which waits for the user's word.
    core
        Injected by the launcher.

    """
    print(core.create_task(core.project_name_at(Path.cwd()), slug, inbox=inbox))
