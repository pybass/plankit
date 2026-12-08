# ruff: noqa: T201  # a command reports by printing
from pathlib import Path

from plankit.cli import params


def run(*, core: params.InjectedCore) -> None:
    """Set up plankit for this project: create its folder in the plan store, and the store itself when it is missing."""
    report = core.init_project(core.project_name_at(Path.cwd()))
    if report.store_created:
        print(f"Created the plan store, a Git repository: {core.store_dir}")
    else:
        print(f"The plan store already exists: {core.store_dir}")
    if report.plans_dir_created:
        print(f"Created the project's folder: {report.plans_dir}")
    else:
        print(f"The project's folder already exists: {report.plans_dir}")
    print(
        "\nAdd this to the agent rules (AGENTS.md or the rules it loads):\n\n"
        "`plankit path` prints the folder with this project's private plans. Search it before you design anything, "
        "and never copy its text into commits or tracked files."
    )
