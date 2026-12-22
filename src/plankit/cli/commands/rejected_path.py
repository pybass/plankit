# ruff: noqa: T201  # a command reports by printing
from pathlib import Path

from plankit.cli import params


def run(*, core: params.InjectedCore) -> None:
    """Print the file with this project's rejected ideas: anything that the project does not want.

    The file is missing while the project has no rejected idea.

    Parameters
    ----------
    core
        Injected by the launcher.

    """
    print(core.entries_file(core.project_name_at(Path.cwd()), "rejected"))
