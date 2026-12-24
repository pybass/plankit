# ruff: noqa: T201  # a command reports by printing
from pathlib import Path

from plankit.cli import params


def run(*, core: params.InjectedCore) -> None:
    """Print this project's rejected ideas: anything that the project does not want, each with the reason.

    Prints nothing when there are none. Outside a Git repository, and in a project that is not in the store, it stops
    with an error.

    Parameters
    ----------
    core
        Injected by the launcher.

    """
    print(core.rejected_text(core.project_name_at(Path.cwd())), end="")
