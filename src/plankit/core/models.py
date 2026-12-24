import re
import tomllib
import unicodedata
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from pathlib import Path
from typing import Literal

from plankit.core.errors import PlankitError

# A task's status: the name of its folder. `inbox` holds an agent's findings, which wait for the user's word. `paused`
# holds unfinished tasks that the user put off on purpose, with all their text. `closed` holds the tasks whose work has
# ended, whatever its end.
type Status = Literal["inbox", "new", "planning", "approved", "doing", "paused", "closed"]
# How the work on a closed task ended, as the `result` line of its header says: the user accepted the result, or the user
# dropped the task.
type Result = Literal["done", "dropped"]
# Where `Core.move_task` takes a task: a status, or the result that closes it. `inbox` is no target: no task goes back there.
type MoveTarget = Literal["new", "planning", "approved", "doing", "paused", "done", "dropped"]
# The two kinds of records that a project keeps in a folder of their own in the store: the name of that folder.
type Records = Literal["tasks", "procedures"]
# The two kinds of numbered entries that a project keeps together in one file in the store: the name of that file without
# `.md`. `rejected` holds what the project does not want, with reasons. `rules` holds the user's instructions for agents.
type Entries = Literal["rejected", "rules"]
# A part of the skill kept apart from its main text: an agent reads it only when it needs it.
type SkillPart = Literal["review", "stop", "procedure", "rejected", "rules"]


@dataclass(frozen=True, slots=True)
class ReviewConfig:
    """The `[review]` table of the config file: the settings of a review of a task or of the work done on it."""

    default_agents: tuple[str, ...] = ()  # who reviews when a request names no agent; empty = one of the main agent's kind


@dataclass(frozen=True, slots=True)
class TuiConfig:
    """The `[tui]` table of the config file: the settings of the TUI."""

    theme: str | None = None  # the theme the TUI starts with; None = Textual's own choice. Only the TUI can check the name.
    text_width: int | Literal["full"] = 100  # the most columns that the text of a record takes; "full" = no limit


@dataclass(frozen=True, slots=True)
class Config:
    """The user's settings for the whole store: each value from the config file, or its default."""

    review: ReviewConfig = ReviewConfig()
    tui: TuiConfig = TuiConfig()
    tags: dict[str, str] = field(default_factory=dict)  # the user's tags: name -> when the tag fits; see `Core.tags`

    @classmethod
    def from_file(cls, config_file: Path) -> Config:
        """Read and check the config file; a missing file gives the defaults.

        Raises PlankitError that names the file and the mistake: broken TOML, an unknown key, a wrong value,
        or a tag whose name or description has a wrong form.
        An unknown key is a mistake so that a misspelled setting is not silently ignored.
        """
        try:
            with config_file.open("rb") as file:
                data = tomllib.load(file)
        except FileNotFoundError:
            return cls()
        except (tomllib.TOMLDecodeError, UnicodeDecodeError) as e:
            raise PlankitError(f"{config_file}: {e}") from e
        if unknown := sorted(data.keys() - {"review", "tui", "tags"}):
            raise PlankitError(f"{config_file}: unknown key `{unknown[0]}`.")
        review = data.get("review", {})
        if not isinstance(review, dict):
            raise PlankitError(f"{config_file}: `review` must be a table.")
        if unknown := sorted(review.keys() - {"default_agents"}):
            raise PlankitError(f"{config_file}: unknown key `review.{unknown[0]}`.")
        default_agents = review.get("default_agents", [])
        if not isinstance(default_agents, list) or not all(isinstance(agent, str) for agent in default_agents):
            raise PlankitError(f'{config_file}: `review.default_agents` must be a list of agent names, such as ["codex"].')
        tui = data.get("tui", {})
        if not isinstance(tui, dict):
            raise PlankitError(f"{config_file}: `tui` must be a table.")
        if unknown := sorted(tui.keys() - {"theme", "text_width"}):
            raise PlankitError(f"{config_file}: unknown key `tui.{unknown[0]}`.")
        theme = tui.get("theme")
        if theme is not None and not isinstance(theme, str):
            raise PlankitError(f'{config_file}: `tui.theme` must be the name of a theme, such as "nord".')
        text_width = tui.get("text_width", TuiConfig().text_width)
        # Not `isinstance`: `true` is an `int` for it.
        if text_width != "full" and (type(text_width) is not int or text_width < 1):
            raise PlankitError(f'{config_file}: `tui.text_width` must be a whole number above 0, such as 80, or "full".')
        tags = data.get("tags", {})
        if not isinstance(tags, dict):
            raise PlankitError(f"{config_file}: `tags` must be a table.")
        for name, description in tags.items():
            if len(name) > 30 or not re.fullmatch(r"[a-z][a-z0-9]*(-[a-z0-9]+)*", name):
                raise PlankitError(
                    f"{config_file}: the tag name `{name}` is wrong. A tag name is lowercase Latin letters and digits, "
                    "with one hyphen between words, such as `data-import`. It starts with a letter and has at most 30 characters."
                )
            # A dotted key or a `[tags.cli]` table gives a valid name with a table as its value.
            if not isinstance(description, str):
                raise PlankitError(
                    f'{config_file}: `tags.{name}` must be a description in quotes, such as cli = "The task changes a command.". '
                    "A tag name has no dot."
                )
            # Cc holds the control characters and most line breaks, Zl and Zp the other two that Python splits lines at.
            # `plankit config` prints a description back as TOML, which refuses control characters such as DEL.
            if not description.strip() or any(unicodedata.category(char) in {"Cc", "Zl", "Zp"} for char in description):
                raise PlankitError(f"{config_file}: the description of the tag `{name}` must be one line of text.")
        return cls(
            review=ReviewConfig(default_agents=tuple(default_agents)),
            tui=TuiConfig(theme=theme, text_width=text_width),
            tags=tags,
        )


@dataclass(frozen=True, slots=True)
class Task:
    """One task in the list of a project's tasks, as `Core.list_tasks` found it."""

    number: int
    status: Status
    title: str  # the task's heading, or the slug of its file while the task has none
    file: Path
    changed: bool  # the store has uncommitted changes in the task
    result: Result | None  # None = the task is not closed, or its header names no result

    @staticmethod
    def heading_in(text: str) -> str:
        """Return the first heading in the text of a task or procedure file, or an empty string when the text has none."""
        return next((line[2:].strip() for line in text.splitlines() if line.startswith("# ")), "")

    @staticmethod
    def result_in(text: str) -> Result | None:
        """Return the result that the header in the text of a task file names in its `result` line.

        None when the text has no header, when the header has no such line, or when the line holds another word than
        `done` or `dropped`: the user may edit the file by hand.
        """
        end = RecordContent.header_end(text)
        for line in text[4:end].splitlines() if end is not None else ():
            if line.startswith("result:"):
                value = line.removeprefix("result:").strip()
                if value == "done":
                    return "done"
                if value == "dropped":
                    return "dropped"
                return None
        return None

    @staticmethod
    def without_ref(text: str, number: int) -> str | None:
        """Return the text of a task file without *number* in the `refs` line of its header; None when the line does not name it.

        A `refs` line that names no other task goes whole: a field never has an empty value.
        """
        end = RecordContent.header_end(text)
        if end is None:
            return None
        lines = text[4:end].splitlines()
        for index, line in enumerate(lines):
            if line.startswith("refs:"):
                refs = [ref.strip() for ref in line.removeprefix("refs:").split(",")]
                if not any(ref.isdecimal() and int(ref) == number for ref in refs):
                    return None
                # The user may edit the line by hand, so an empty item goes too, and any other item stays as it is.
                kept = [ref for ref in refs if ref and not (ref.isdecimal() and int(ref) == number)]
                lines[index : index + 1] = [f"refs: {', '.join(kept)}"] if kept else []
                return "---\n" + "".join(f"{line}\n" for line in lines) + text[end + 1 :]
        return None

    @staticmethod
    def has_open_questions(text: str) -> bool:
        """Return whether the text of a task file has an `## Open questions` section with any text in it.

        The section ends at the next heading of level one or two.
        """
        in_section = False
        for line in text.splitlines():
            if line.startswith(("# ", "## ")):
                in_section = line.strip() == "## Open questions"
            elif in_section and line.strip():
                return True
        return False


@dataclass(frozen=True, slots=True)
class Procedure:
    """One procedure in the list of a project's procedures, as `Core.list_procedures` found it."""

    number: int
    title: str  # the procedure's heading, or the slug of its file while the procedure has none
    file: Path
    changed: bool  # the store has uncommitted changes in the procedure


@dataclass(frozen=True, slots=True)
class EntryList:
    """The project's file of rejected ideas or of rules, as `Core.entry_list` found it."""

    entries: Entries
    count: int  # the entries in the file; 0 while the file is missing
    changed: bool  # the store has uncommitted changes in the file, its deletion included

    @staticmethod
    def count_in(text: str) -> int:
        """Return the number of entries in the text of the file: the list items that start with a number in bold, as `- **7.`.

        An entry may wrap over several lines, so the lines are not counted.
        """
        return len(re.findall(r"^- \*\*\d+\.", text, re.MULTILINE))


@dataclass(frozen=True, slots=True)
class DiffLine:
    """One line of the comparison of two texts of a file in the store."""

    kind: Literal["same", "removed", "added"]
    text: str  # the line without its line break

    @staticmethod
    def between(old: str, new: str) -> tuple[DiffLine, ...]:
        """Compare two texts line by line: every line of *new* in its order, and among them each line that only *old* has.

        The lines that only *old* has stand before the lines of *new* that took their place.
        """
        old_lines, new_lines = old.splitlines(), new.splitlines()
        lines = []
        # `autojunk=False`: by default a line that repeats often in a long text, such as an empty one, is never matched.
        matcher = SequenceMatcher(None, old_lines, new_lines, autojunk=False)
        for tag, old_start, old_end, new_start, new_end in matcher.get_opcodes():
            if tag == "equal":
                lines += [DiffLine("same", line) for line in new_lines[new_start:new_end]]
            else:
                lines += [DiffLine("removed", line) for line in old_lines[old_start:old_end]]
                lines += [DiffLine("added", line) for line in new_lines[new_start:new_end]]
        return tuple(lines)


@dataclass(frozen=True, slots=True)
class RecordContent:
    """What the file of a task, of a procedure, of the rejected ideas, or of the rules held when `Core` read it for the TUI."""

    file: Path  # where the record is now; another session may have moved a task since it was listed
    header: str  # the lines between the two `---` marks; empty when the file has no header, as a procedure has none
    body: str  # the Markdown after the header
    # The whole file, header included, against its text in the store's last commit. None = nothing to compare: the
    # lines are the same, or the file was never committed.
    diff: tuple[DiffLine, ...] | None
    # The store has uncommitted changes in the file. True also where `diff` is None: for a file that was never
    # committed, for a task that was moved without a commit, and for a change in the last line break alone.
    changed: bool
    # The file does not exist; only the file of rejected ideas and the file of rules may be missing: while the project
    # has no such entry, or after a deletion. The text is then empty.
    missing: bool = False

    @staticmethod
    def header_end(text: str) -> int | None:
        """Return where the header ends in the text of a task file: the index of the line break before its closing `---`.

        The header is the lines between a first line of `---` and the next such line. None for a text without a header.
        """
        if text.startswith("---\n") and (end := text.find("\n---\n", 3)) != -1:
            return end
        return None


@dataclass(frozen=True, slots=True)
class InitReport:
    """What `Core.init_project` left behind: the project's folder in the store, and which parts it had to create."""

    project_dir: Path
    store_created: bool
    project_dir_created: bool


@dataclass(frozen=True, slots=True)
class CommitReport:
    """What a commit in the store did: the commit it made, and whether the push to the store's remote failed."""

    summary: str  # Git's summary of the commit
    push_error: str | None  # why the push failed; None when it worked or the store has no remote


@dataclass(frozen=True, slots=True)
class MoveReport:
    """What `Core.move_task` did: where the task is now, and the commit of the move."""

    task_file: Path
    commit: CommitReport | None  # None = no commit was made
    changes_wait: bool  # the task had uncommitted changes, and the move left them for the user's word


@dataclass(frozen=True, slots=True)
class DeleteReport:
    """What `Core.delete_task` did: the commit of the deletion, and the tasks whose `refs` line lost the deleted number."""

    commit: CommitReport | None  # None = no commit was made
    refs_removed: tuple[int, ...]  # the numbers of the tasks whose `refs` named the deleted task
    refs_wait: tuple[int, ...]  # those of them that had uncommitted changes: their new `refs` waits for the user's word


@dataclass(frozen=True, slots=True)
class SkillStubReport:
    """What `Core.install_skill_stub` left behind: the file of the stub, and whether it had to write it."""

    stub_file: Path
    written: bool  # False = the same stub was already there
