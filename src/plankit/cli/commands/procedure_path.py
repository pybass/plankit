# ruff: noqa: T201  # a command reports by printing
from pathlib import Path

from plankit.cli import params


def run(procedure: int | None = None, *, core: params.InjectedCore) -> None:
    """Print the folder with this project's procedures, or the file of one procedure.

    Parameters
    ----------
    procedure
        The number of a procedure. With it, the path of that procedure's file is printed.
    core
        Injected by the launcher.

    """
    project_name = core.project_name_at(Path.cwd())
    print(core.procedures_dir(project_name) if procedure is None else core.procedure_file(project_name, procedure))
