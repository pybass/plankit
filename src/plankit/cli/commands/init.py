# ruff: noqa: T201  # a command reports by printing
from pathlib import Path

from plankit.cli import params


def run(*, core: params.InjectedCore) -> None:
    """Set up plankit for this project: create its folder in the task store, and the store itself when it is missing."""
    report = core.init_project(core.project_name_at(Path.cwd()))
    if report.store_created:
        print(f"Created the task store, a Git repository: {core.store_dir}")
    else:
        print(f"The task store already exists: {core.store_dir}")
    if report.project_dir_created:
        print(f"Created the project's folder: {report.project_dir}")
    else:
        print(f"The project's folder already exists: {report.project_dir}")
