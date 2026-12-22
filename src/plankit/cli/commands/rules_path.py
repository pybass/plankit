# ruff: noqa: T201  # a command reports by printing
from pathlib import Path

from plankit.cli import params


def run(*, core: params.InjectedCore) -> None:
    """Print the path of the file with the user's rules for this project.

    The file is missing while the project has no rule.

    Parameters
    ----------
    core
        Injected by the launcher.

    """
    print(core.entries_file(core.project_name_at(Path.cwd()), "rules"))
