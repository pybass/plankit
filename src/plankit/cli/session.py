# ruff: noqa: T201  # a command reports by printing
"""The agent session that runs a command."""

import os
import sys

from plankit.core.core import Core


def bind(core: Core, project_name: str, task: int) -> None:
    """Tell the core that the Claude Code session running this command works on the task; does nothing outside Claude Code.

    Claude Code gives every command it runs the id of its session in `CLAUDE_CODE_SESSION_ID`. The `claude-hook`
    command later gets the same id from Claude Code and names the session. A record that cannot be written gives a
    warning on stderr, never an error: the command has done its own work, and an agent that may not write files, such
    as a reviewer, must still be able to run it.
    """
    session_id = os.environ.get("CLAUDE_CODE_SESSION_ID")
    if not session_id:
        return
    try:
        core.bind_session(session_id, project_name, task)
    except OSError as e:
        print(f"warning: the task of this session is not recorded, so plankit will not name the session: {e}", file=sys.stderr)
