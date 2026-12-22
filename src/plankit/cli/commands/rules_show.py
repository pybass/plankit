# ruff: noqa: T201  # a command reports by printing
from pathlib import Path

from plankit.cli import params


def run(*, core: params.InjectedCore) -> None:
    """Print the user's rules for agents in this project, which win over its `AGENTS.md`.

    Prints nothing when there are none, also outside a Git repository and in a project that is not in the store.

    Parameters
    ----------
    core
        Injected by the launcher.

    """
    print(core.rules_text(Path.cwd()), end="")
