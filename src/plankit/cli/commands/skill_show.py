# ruff: noqa: T201  # a command reports by printing
from plankit.cli import params
from plankit.core.models import SkillPart


def run(part: SkillPart | None = None, *, core: params.InjectedCore) -> None:
    """Print the skill that teaches an agent to work with the tasks, as this version of plankit has it.

    An agent runs this command when it loads the stub that `plankit skill install` writes.

    Parameters
    ----------
    part
        A part of the skill that is kept apart from its main text: `review` prints the rules of a review,
        `stop` how to put aside, pause, drop, or delete a task, `procedure` the rules of a procedure,
        `rejected` the rules of a rejected idea, and `rules` how to write the user's rules.
    core
        Injected by the launcher.

    """
    print(core.skill_text(part), end="")
