# ruff: noqa: T201  # a command reports by printing
from plankit.cli import params


def run(*, core: params.InjectedCore) -> None:
    """Print the tags that an agent may put on a task, each with the description that tells when it fits.

    The list is `bug`, which comes with plankit, and the tags of the `[tags]` table in the config file.
    """
    for name, description in core.tags().items():
        print(f"{name}: {description}")
