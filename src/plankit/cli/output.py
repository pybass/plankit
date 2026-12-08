# ruff: noqa: T201  # a command reports by printing
"""What several commands print the same way."""

import sys

from plankit.core.models import CommitReport


def print_commit(report: CommitReport) -> None:
    """Print Git's summary of a commit in the plan store, and a warning on stderr when the push to the remote failed."""
    print(report.summary)
    if report.push_error is not None:
        # An agent, not the user, usually reads this, so the warning asks to be passed on.
        print(
            f"warning: the commit is saved, but the push to the remote failed: {report.push_error}\n"
            "The remote copy is behind until a later commit by plankit pushes. An agent that reads this tells the user.",
            file=sys.stderr,
        )
