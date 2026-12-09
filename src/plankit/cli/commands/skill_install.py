# ruff: noqa: T201  # a command reports by printing
from pathlib import Path
from typing import Annotated

from cyclopts import Parameter

from plankit.cli import params


# negative="": cyclopts would add a `--no-force` flag, which says nothing here.
def run(folder: Path, *, force: Annotated[bool, Parameter(negative="")] = False, core: params.InjectedCore) -> None:
    """Install the skill for one agent: write a stub as `plankit/SKILL.md` in the folder where the agent keeps its skills.

    The stub holds the skill's name and description, and tells the agent to take the text from `plankit skill show`.
    So the agent follows the skill of the installed plankit, and an upgrade of plankit needs a new install only when
    it changes the stub. The same stub that is already there stays untouched. Anything else at `plankit` in the
    folder stops the command.

    Parameters
    ----------
    folder
        The folder where the agent keeps its skills. It is created when it is missing.
    force
        Replace what is at `plankit` in the folder: a link is removed, and a folder goes with all its files.
    core
        Injected by the launcher.

    """
    report = core.install_skill_stub(folder, force=force)
    print(f"{'Installed the skill' if report.written else 'The skill is already installed'}: {report.stub_file}")
