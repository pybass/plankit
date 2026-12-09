# ruff: noqa: T201  # a command reports by printing
import json
import sys

from plankit.cli import params
from plankit.core.errors import PlankitError


def run(*, core: params.InjectedCore) -> None:
    """Name a Claude Code session after the task it works on; made for a `UserPromptSubmit` hook of Claude Code.

    Reads the hook's JSON from standard input. Prints the name once, in the hook's answer format, when an agent of
    the session has opened or moved a task. Otherwise prints nothing.

    Parameters
    ----------
    core
        Injected by the launcher.

    """
    try:
        hook_input = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        raise PlankitError("Standard input is not the JSON of a Claude Code hook.") from e
    session_id = hook_input.get("session_id") if isinstance(hook_input, dict) else None
    if not isinstance(session_id, str):
        raise PlankitError("Standard input is not the JSON of a Claude Code hook.")
    title = core.take_session_title(session_id)
    # Claude Code adds any other text printed here to the user's prompt, so nothing is printed without a title.
    if title is not None:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "sessionTitle": title}}))
