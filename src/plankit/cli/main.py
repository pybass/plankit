"""CLI client: the commands that agents and people run, and the start of the TUI when no command is given."""

import sys
from typing import Annotated

from cyclopts import App, Parameter

import plankit
from plankit.cli.commands import (
    claude_hook,
    commit,
    config,
    delete,
    init,
    move,
    new,
    path,
    procedure_new,
    procedure_path,
    rejected_path,
    rejected_show,
    rename,
    rules_path,
    rules_show,
    skill_install,
    skill_show,
    tags,
)
from plankit.core.core import Core
from plankit.core.errors import PlankitError
lazy from plankit.tui.app import PlankitApp  # Textual loads only when the TUI opens, so the commands stay fast

# parse_mode="strict": the launcher's own `--task` stays out of the help of the commands, and no command takes it.
app = App(
    name="plankit", help=f"{plankit.__doc__}\n\nWithout a command, `plankit` opens a TUI to read the tasks.", parse_mode="strict"
)
app["--help"].show = False  # both flags keep working; they are just noise in the command list
app["--version"].show = False
# Explicit sort_key on every command fixes the help order (cyclopts sorts alphabetically without it).
app.command(init.run, name="init", sort_key=1)
app.command(path.run, name="path", sort_key=2)
app.command(new.run, name="new", sort_key=3)
app.command(move.run, name="move", sort_key=4)
app.command(rename.run, name="rename", sort_key=5)
app.command(commit.run, name="commit", sort_key=6)
app.command(delete.run, name="delete", sort_key=7)
# cyclopts takes the settings of a group of commands on the group itself, not where it is registered.
procedure_app = App(
    name="procedure",
    sort_key=8,
    help="Find and create this project's procedures: private instructions for jobs that are run many times.",
)
procedure_app.command(procedure_path.run, name="path", sort_key=1)
procedure_app.command(procedure_new.run, name="new", sort_key=2)
app.command(procedure_app)
rejected_app = App(name="rejected", sort_key=9)  # its help is the docstring of its default command
rejected_app.default(rejected_show.run)
rejected_app.command(rejected_path.run, name="path", sort_key=1)
app.command(rejected_app)
rules_app = App(name="rules", sort_key=10)  # its help is the docstring of its default command
rules_app.default(rules_show.run)
rules_app.command(rules_path.run, name="path", sort_key=1)
app.command(rules_app)
app.command(tags.run, name="tags", sort_key=11)
app.command(config.run, name="config", sort_key=12)
skill_app = App(name="skill", sort_key=13, help="Print the skill that teaches an agent to work with the tasks, or install it.")
skill_app.command(skill_show.run, name="show", sort_key=1)
skill_app.command(skill_install.run, name="install", sort_key=2)
app.command(skill_app)
app.command(claude_hook.run, name="claude-hook", sort_key=14)


@app.meta.default
def launcher(*tokens: Annotated[str, Parameter(show=False, allow_leading_hyphen=True)], task: int | None = None) -> None:
    """Run the selected command, building the Core only when it asks for one; with no command, open the TUI.

    Parameters
    ----------
    *tokens
        The command and its arguments, as typed.
    task
        Open the TUI with the cursor on the task with this number.

    """
    if task is not None and tokens:
        raise PlankitError(
            "`--task` opens the TUI, so it goes without a command. A command takes the number alone, such as `plankit path 18`."
        )
    # Without a terminal `plankit` prints the help, also with `--task`: an agent or a script that runs it would hang in the TUI.
    if not tokens and sys.stdin.isatty() and sys.stdout.isatty():
        PlankitApp(Core.from_environment(), task).run()
        return
    command, bound, ignored = app.parse_args(tokens)
    if "core" not in ignored:  # --help, --version and a bare `plankit` take no core
        command(*bound.args, **bound.kwargs)
        return
    command(*bound.args, **bound.kwargs, core=Core.from_environment())


def main() -> None:
    """Console-script entry point: map PlankitError to a clean one-line exit."""
    try:
        app.meta()
    except PlankitError as e:
        sys.exit(f"error: {e}")
