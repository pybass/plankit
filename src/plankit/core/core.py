"""The application core: the task store and every operation on it, in one class."""

import contextlib
import os
import re
import shutil
import subprocess
import unicodedata
from collections.abc import Sequence
from datetime import date
from importlib import resources
from pathlib import Path

from plankit.core.errors import PlankitError
from plankit.core.models import (
    CommitReport,
    Config,
    DeleteReport,
    DiffLine,
    Entries,
    EntryList,
    InitReport,
    MoveReport,
    Procedure,
    RecordContent,
    Records,
    Result,
    SkillPart,
    SkillStubReport,
    Status,
    Task,
)

# The statuses a task may move to from each status. Keyed by `str`: the current status is read from a folder's name.
# A move to `closed` or out of it depends on the task's result too: see `Core.move_task`.
ALLOWED_MOVES: dict[str, tuple[Status, ...]] = {
    "inbox": ("new",),
    "new": ("planning", "doing", "paused", "closed"),
    "planning": ("approved", "new", "paused", "closed"),
    "approved": ("doing", "planning", "closed"),
    "doing": ("planning", "closed"),
    "paused": ("planning", "new", "closed"),
    "closed": ("doing", "new"),
}

# The tags that come with plankit, for every store; see `Core.tags`.
SYSTEM_TAGS = {
    "bug": (
        "Something that exists works wrong: it fails, or it does not do what the docs or an earlier decision say. "
        "A missing ability, or a wish to change a design, is not a bug."
    ),
}

# What an agent reads before the rules of a project; see `Core.rules_text`.
RULES_PREFACE = """\
These rules are direct instructions from the user, for all your work in this project.
- The user wrote them to override the project's agent rules, such as AGENTS.md: where the two differ, follow the rule below.
- They may be private. Never quote a rule or name its number in commits, pull requests, code comments, or tracked files.
  Text that a rule tells you to write there is not a quote: write it."""


class Core:
    """The application without an interface: owns the task store and every operation on it.

    The store is one Git repository with the tasks, the procedures, the rejected ideas, and the rules of all projects, one
    folder per project under `projects/`: its tasks are in the `tasks` folder there, its procedures in `procedures`, its
    rejected ideas in `rejected.md`, and its rules in `rules.md`.
    Clients call these methods and show PlankitError messages to the user. Building a Core reads the store's config
    file and changes nothing on disk; it raises PlankitError when the file has a mistake, so no operation runs with
    settings the user did not mean.
    """

    def __init__(self, store_dir: Path) -> None:
        self.store_dir = store_dir
        self.projects_dir = store_dir / "projects"
        self.config_file = store_dir / "config.toml"
        self.config = Config.from_file(self.config_file)

    @classmethod
    def from_environment(cls) -> Core:
        """Build a Core for the user's store: the folder that `PLANKIT_DIR` names, or `~/.plankit` when it is unset or empty.

        Every client builds its Core here, so all of them work with the same store and the same settings. Raises
        PlankitError when the value is not an absolute path: a relative one would name a different store from each
        working folder.
        """
        value = os.environ.get("PLANKIT_DIR")
        if not value:
            return cls(Path.home() / ".plankit")
        store_dir = Path(value)
        if not store_dir.is_absolute():
            raise PlankitError(f"PLANKIT_DIR must be an absolute path, not {value!r}.")
        return cls(store_dir)

    @staticmethod
    def project_name_at(directory: Path) -> str:
        """Return the name of the project that *directory* belongs to; raises PlankitError outside a Git repository.

        The main checkout names the project, so every Git worktree of a project shares its tasks.
        """
        # Git lists the main checkout first.
        main_checkout = _git("worktree", "list", "--porcelain", cwd=directory).splitlines()[0].removeprefix("worktree ")
        return Path(main_checkout).name

    def tasks_dir(self, project_name: str) -> Path:
        """Return the folder with the project's tasks; `_records_dir` says when it is created and what is raised."""
        return self._records_dir(project_name, "tasks")

    def procedures_dir(self, project_name: str) -> Path:
        """Return the folder with the project's procedures; `_records_dir` says when it is created and what is raised."""
        return self._records_dir(project_name, "procedures")

    def entries_file(self, project_name: str, entries: Entries) -> Path:
        """Return the file with the project's rejected ideas or with its rules.

        The file is missing while the project has no such entry: an agent creates it with the first one. Raises
        PlankitError when the project's folder is missing.
        """
        return self._project_dir(project_name) / f"{entries}.md"

    def _project_dir(self, project_name: str) -> Path:
        """Return the project's folder in the store; raises PlankitError when it is missing.

        The folder is never created here: a renamed project must not quietly get an empty set of tasks.
        """
        project_dir = self.projects_dir / project_name
        if not project_dir.is_dir():
            raise PlankitError(
                f"{project_dir} does not exist. Run `plankit init` in a new project; "
                f"after the project was renamed, rename its old folder in {self.projects_dir}."
            )
        return project_dir

    def _records_dir(self, project_name: str, records: Records) -> Path:
        """Return the folder of the project's tasks or of its procedures, inside the project's folder in the store.

        The folder is created when it is missing: Git keeps no empty folder, so a store that came from `git clone`
        lacks it for a project without such records. Raises PlankitError when the project's folder is missing, or when
        the folder of the records cannot be created.
        """
        records_dir = self._project_dir(project_name) / records
        try:
            records_dir.mkdir(exist_ok=True)
        except OSError as e:
            raise PlankitError(f"{records_dir}: {e}") from e
        return records_dir

    def task_file(self, project_name: str, number: int) -> Path:
        """Return the file of the numbered task of the project, whatever its status.

        Raises PlankitError when the task does not exist, when its number has more than one file, or when the
        project's folder is missing. For a task that was deleted, the error says so, with the reason of the deletion.
        """
        tasks_dir = self.tasks_dir(project_name)
        task_files = sorted(tasks_dir.glob(f"*/{number:04d}-*.md"))
        if not task_files:
            raise self._missing_task_error(tasks_dir, number)
        if len(task_files) > 1:
            raise PlankitError(f"Task {number} has more than one file: {', '.join(map(str, task_files))}. Leave one of them.")
        return task_files[0]

    @staticmethod
    def _missing_task_error(tasks_dir: Path, number: int) -> PlankitError:
        """Return the error for a task number that has no file in *tasks_dir*.

        When the store's history holds a commit that deleted a file of the number, the error says that the task was
        deleted, and gives the body of that commit's message, where `delete_task` keeps the reason. A commit of a move
        may delete the old path too, so the number counts as deleted only because it has no file now.
        """
        # `git log` fails while `HEAD` has no commit; with `--ignore-missing`, `rev-list` prints nothing for it instead.
        if _git("rev-list", "--max-count=1", "--ignore-missing", "HEAD", cwd=tasks_dir):
            pathspec = f":(glob)*/{number:04d}-*.md"
            deletion = _git("log", "--max-count=1", "--diff-filter=D", "--format=%H%n%b", "--", pathspec, cwd=tasks_dir)
            if deletion:
                reason = deletion.partition("\n")[2].strip()
                return PlankitError(f"Task {number} was deleted" + (f": {reason}" if reason else "."))
        return PlankitError(f"Task {number} is not in {tasks_dir}.")

    def project_names(self) -> list[str]:
        """Return the names of the projects that have a folder in the store, sorted; empty when the store has none."""
        if not self.projects_dir.is_dir():
            return []
        return sorted(path.name for path in self.projects_dir.iterdir() if path.is_dir())

    def list_tasks(self, project_name: str) -> list[Task]:
        """Return every task of the project by status, the tasks in work first, and the latest change first inside a status.

        The time of a task's last change is the time its file was last saved: an edit, also one that is not committed,
        a move by `move_task`, and a rename by `rename_task`. Tasks saved at the same moment go by number, the highest first.
        Each task says whether the store has uncommitted changes in it, and a closed task names its result. A file that
        is not named as a task is left out. A task with no heading, or with a file that cannot be read, has its slug as
        the title.
        Raises PlankitError when the project's folder is missing, or when Git cannot read the store.
        """
        tasks_dir = self.tasks_dir(project_name)
        # `--no-optional-locks`: a plain status may take the store's index lock, and a commit of another session then fails.
        # `-z` gives each path without quotes. A task that changed its status gives two entries, and the second is a bare path.
        entries = _git("--no-optional-locks", "status", "--porcelain", "-z", "--untracked-files=all", "--", ".", cwd=tasks_dir)
        changed = {int(match[1]) for entry in entries.split("\0") if (match := re.search(r"/(\d+)-[^/]*\.md$", entry))}
        tasks = []
        # What is in work comes first, then the statuses from the nearest to the work to the farthest; closed tasks come last.
        # The findings of the inbox are not tasks yet, so they come after `new`. Paused tasks wait on purpose, so they come
        # after the inbox, which waits for the user's word.
        statuses: tuple[Status, ...] = ("doing", "approved", "planning", "new", "inbox", "paused", "closed")
        for status in statuses:
            tasks_of_status = []
            for task_file in (tasks_dir / status).glob("*.md"):
                match = re.fullmatch(r"(\d+)-(.+)\.md", task_file.name)
                if not match:
                    continue
                saved_at = 0  # a file whose time cannot be read goes last in its status
                result = None
                try:
                    saved_at = task_file.stat().st_mtime_ns
                    text = task_file.read_text()
                    title = Task.heading_in(text) or match[2]
                    if status == "closed":
                        result = Task.result_in(text)
                except FileNotFoundError:
                    continue  # another session moved the task after the folder was listed; the next call finds it
                except OSError, UnicodeDecodeError:
                    title = match[2]  # the task is listed all the same; `read_task` says why its file cannot be read
                number = int(match[1])
                task = Task(number=number, status=status, title=title, file=task_file, changed=number in changed, result=result)
                tasks_of_status.append((saved_at, task))
            tasks += [task for _, task in sorted(tasks_of_status, key=lambda item: (item[0], item[1].number), reverse=True)]
        return tasks

    def read_task(self, project_name: str, number: int) -> RecordContent:
        """Read the numbered task of the project from disk, wherever its file is now, as its header and its Markdown.

        The task also comes with the diff of its whole file against its text in the store's last commit. That text is
        found by the task's number, so a task that was moved without a commit is compared with its text in the old
        status folder, not shown as a new file. The task also says whether the store has uncommitted changes in it, as
        Git sees them at this moment. Raises PlankitError when the task does not exist, when its number has
        more than one file, when the file or its text in the last commit cannot be read, when Git cannot read the
        store, or when the project's folder is missing.
        """
        tasks_dir = self.tasks_dir(project_name)
        task_file = self.task_file(project_name, number)
        try:
            text = task_file.read_text()
        except (OSError, UnicodeDecodeError) as e:  # another session may move the task between the search and the reading
            raise PlankitError(f"{task_file}: {e}") from e
        header, body = "", text
        if (end := RecordContent.header_end(text)) is not None:
            header, body = text[4:end], text[end + 5 :]
        diff = _diff_with_head(tasks_dir, rf"[^/]+/{number:04d}-[^/]*\.md", task_file, text)
        changed = _has_changes(tasks_dir, f":(glob)*/{number:04d}-*.md")
        return RecordContent(file=task_file, header=header, body=body, diff=diff, changed=changed)

    def list_procedures(self, project_name: str) -> list[Procedure]:
        """Return every procedure of the project by number; each says whether the store has uncommitted changes in it.

        A file that is not named as a procedure is left out. A procedure with no heading, or with a file that cannot be
        read, has its slug as the title. Raises PlankitError when the project's folder is missing, or when Git cannot
        read the store.
        """
        procedures_dir = self.procedures_dir(project_name)
        # `--no-optional-locks`: a plain status may take the store's index lock, and a commit of another session then fails.
        entries = _git(
            "--no-optional-locks", "status", "--porcelain", "-z", "--untracked-files=all", "--", ".", cwd=procedures_dir
        )
        changed = {int(match[1]) for entry in entries.split("\0") if (match := re.search(r"/(\d+)-[^/]*\.md$", entry))}
        procedures = []
        for procedure_file in procedures_dir.glob("*.md"):
            match = re.fullmatch(r"(\d+)-(.+)\.md", procedure_file.name)
            if not match:
                continue
            try:
                title = Task.heading_in(procedure_file.read_text()) or match[2]
            except FileNotFoundError:
                continue  # deleted by hand after the folder was listed
            except OSError, UnicodeDecodeError:
                title = match[2]  # the procedure is listed all the same; `read_procedure` says why its file cannot be read
            number = int(match[1])
            procedures.append(Procedure(number=number, title=title, file=procedure_file, changed=number in changed))
        return sorted(procedures, key=lambda procedure: procedure.number)

    def read_procedure(self, project_name: str, number: int) -> RecordContent:
        """Read the numbered procedure of the project from disk, with its diff against the store's last commit.

        The whole text is the body: a procedure has no header. Raises PlankitError when the procedure does not exist,
        when its number has more than one file, when the file or its text in the last commit cannot be read, when Git
        cannot read the store, or when the project's folder is missing.
        """
        procedure_file = self.procedure_file(project_name, number)
        try:
            text = procedure_file.read_text()
        except (OSError, UnicodeDecodeError) as e:
            raise PlankitError(f"{procedure_file}: {e}") from e
        procedures_dir = procedure_file.parent
        diff = _diff_with_head(procedures_dir, rf"{number:04d}-[^/]*\.md", procedure_file, text)
        changed = _has_changes(procedures_dir, f":(glob){number:04d}-*.md")
        return RecordContent(file=procedure_file, header="", body=text, diff=diff, changed=changed)

    def entry_list(self, project_name: str, entries: Entries) -> EntryList:
        """Return the number of the project's rejected ideas or rules, and whether their file has uncommitted changes.

        A missing file, or one that cannot be read, has no entries: `read_entries` says why it cannot be read. Raises
        PlankitError when Git cannot read the store, or when the project's folder is missing.
        """
        file = self.entries_file(project_name, entries)
        try:
            text = file.read_text()
        except OSError, UnicodeDecodeError:
            text = ""
        changed = _has_changes(file.parent, f":(literal){file.name}")
        return EntryList(entries=entries, count=EntryList.count_in(text), changed=changed)

    def read_entries(self, project_name: str, entries: Entries) -> RecordContent:
        """Read the file of the project's rejected ideas or rules from disk, with its diff against the store's last commit.

        A missing file is read as an empty text and marked so; when the last commit has the file, the diff shows its
        deletion. Raises PlankitError when the file or its text in the last commit cannot be read, when Git cannot read
        the store, or when the project's folder is missing.
        """
        file = self.entries_file(project_name, entries)
        missing = False
        try:
            text = file.read_text()
        except FileNotFoundError:
            text, missing = "", True
        except (OSError, UnicodeDecodeError) as e:
            raise PlankitError(f"{file}: {e}") from e
        diff = _diff_with_head(file.parent, re.escape(file.name), file, text)
        changed = _has_changes(file.parent, f":(literal){file.name}")
        return RecordContent(file=file, header="", body=text, diff=diff, changed=changed, missing=missing)

    def rules_text(self, directory: Path) -> str:
        """Return the rules of the project that *directory* belongs to, as an agent must read them; empty without rules.

        The text starts with what an agent must know to use the rules, also an agent that has not loaded the skill. An
        agent asks for the rules in any folder, at the start of any work, so a folder outside a Git repository and a
        project that is not in the store have no rules and are no error. Raises PlankitError when Git fails in a
        repository, or when the file of the rules cannot be read: the agent would otherwise work without the rules, and
        nobody would notice.
        """
        # Git gives the same exit code for a folder outside a repository and for a repository that it cannot read.
        if not any((folder / ".git").exists() for folder in (directory, *directory.parents)):
            return ""
        project_name = self.project_name_at(directory)
        if not (self.projects_dir / project_name).is_dir():
            return ""
        file = self.entries_file(project_name, "rules")
        try:
            text = file.read_text()
        except FileNotFoundError:
            return ""
        except (OSError, UnicodeDecodeError) as e:
            raise PlankitError(f"{file}: {e}") from e
        # The heading stays in the file when the last rule is removed.
        if all(not line.strip() or line.startswith("# ") for line in text.splitlines()):
            return ""
        return f"{RULES_PREFACE}\n\n{text}"

    def init_project(self, project_name: str) -> InitReport:
        """Create the project's folder in the store, and the store itself with its parent folders when it is missing.

        What exists stays as it is. The folders of the tasks and of the procedures are not created here: see `_records_dir`.
        """
        store_created = not (self.store_dir / ".git").exists()
        if store_created:
            self.store_dir.mkdir(parents=True, exist_ok=True)
            _git("init", "--quiet", cwd=self.store_dir)
        project_dir = self.projects_dir / project_name
        project_dir_created = not project_dir.is_dir()
        if project_dir_created:
            project_dir.mkdir(parents=True)
        return InitReport(project_dir=project_dir, store_created=store_created, project_dir_created=project_dir_created)

    def commit_tasks(self, project_name: str, numbers: Sequence[int], message: str) -> CommitReport | None:
        """Commit the changes in the numbered tasks of the project to the store's history; no other task is touched.

        A task that changed its status is committed at both its old and its new path. The commit message is the
        project's name, the task numbers, and *message*. When the store has a remote, the store's history is then
        pushed to it. A failed push is reported, never raised: the commit stays, and the next push carries it too.
        Returns None when none of the tasks has changed; nothing is pushed then. Raises PlankitError when no number is
        given, when a task does not exist, or when the project's folder is missing. `task_file` says what the error
        tells about a deleted task.
        """
        tasks_dir = self.tasks_dir(project_name)
        if not numbers:
            raise PlankitError("Give the numbers of the tasks to commit.")
        pathspecs = []
        for number in numbers:
            pattern = f"*/{number:04d}-*.md"
            if not any(tasks_dir.glob(pattern)):
                raise self._missing_task_error(tasks_dir, number)
            pathspecs.append(f":(glob){pattern}")
        return self._commit(project_name, "tasks", numbers, pathspecs, message)

    def _commit(
        self, project_name: str, records: Records, numbers: Sequence[int], pathspecs: Sequence[str], message: str
    ) -> CommitReport | None:
        """Commit the changes at *pathspecs* in the project's tasks or procedures, and push them; see `commit_tasks`.

        Each pathspec is relative to the folder of the *records*. The commit message names the *records* before the
        *numbers*.
        """
        records_dir = self._records_dir(project_name, records)
        # Git resolves a pathspec from its working folder, so the project's name, which may hold glob characters,
        # stays out of the pattern.
        _git("add", "--all", "--", *pathspecs, cwd=records_dir)
        word = records if len(numbers) > 1 else records.removesuffix("s")
        subject = f"{project_name}: {word} {', '.join(map(str, numbers))}: {message}"
        return self._commit_paths(records_dir, pathspecs, subject)

    def _commit_paths(self, folder: Path, pathspecs: Sequence[str], subject: str) -> CommitReport | None:
        """Commit the staged changes at *pathspecs* with *subject* as the message, and push them; see `commit_tasks`.

        Each pathspec is relative to *folder*, a folder in the store. The caller stages the changes. Returns None when
        nothing at the pathspecs is staged.
        """
        if not _git("diff", "--cached", "--name-only", "--", *pathspecs, cwd=folder):
            return None
        # The paths keep changes that another session or project has staged out of this commit.
        summary = _git("commit", "--message", subject, "--", *pathspecs, cwd=folder).strip()
        push_error = None
        if _git("remote", cwd=self.store_dir):
            try:
                # A remote that does not answer must not hold the command, and the agent that runs it, for minutes.
                _git("push", "--quiet", cwd=self.store_dir, timeout=30)
            except PlankitError as e:
                push_error = str(e)
        return CommitReport(summary=summary, push_error=push_error)

    def move_task(  # noqa: PLR0915  # one move and its rollback share the old path, text, and time
        self, project_name: str, number: int, status: Status, *, reason: str | None = None, result: Result | None = None
    ) -> MoveReport:
        """Move the numbered task of the project to the folder of *status*, and commit it when the rules of a commit say so.

        A move from `planning` to `approved` is refused while the task has open questions. A move to `paused` with a
        *reason* writes it as the `paused` line, the last line of the task's header, in place of an older one; a
        reason that is empty after its spaces are stripped is no reason.
        A move to `closed` needs a *result*. `dropped` closes a task from any status but `inbox`, and `done` only from
        `doing`: a task that was not in work has no result to accept. A finding is never closed: it becomes a task, a
        rejected idea, or it is deleted. The move writes `closed` with today's date and `result` as
        the last lines of the task's header, and a move out of `closed` removes both. A task closed as `done` returns
        only to `doing`, and one closed as `dropped` only to `new`, so a dropped task does not reach `doing` past the
        user's approval. A move out of `paused` removes the `paused` line, the reason of the pause.
        The moved file gets the time of the move, so `list_tasks` lists the task first in its new status. A move to
        `approved`, `paused`, or `closed`, and a move to `new` from `planning` or `inbox`, is the user's word,
        so it is always committed, with the task's uncommitted text: no unread edit hides in a folded group. The agent cuts the
        task only after the move from `planning` to `new`, so the commit of that move keeps the full text in the store's
        history. Any other move is committed only when the task had no uncommitted change; a task that had one is moved
        and left uncommitted, for the user to read. `commit_tasks` makes and pushes the commit, with the status change as the
        message, and the result after it for a move to `closed`. When the header cannot be written or the commit fails,
        the task is put back where it was, with its old text and time. After the move, also when the task was put back,
        every status folder of the project that is empty is
        removed, so a folder is gone when its last task leaves it; a folder that holds any file, or that cannot be
        removed, stays. A move that is refused removes nothing. Raises PlankitError when the task does not exist, when
        its number has more than one file, when the move is not in `ALLOWED_MOVES`, when a reason is given for a move to
        another status than `paused` or is more than one line, when a move to `closed` has no result or another move has
        one, when the result does not allow the move, when a closed task names no result in its header, when the task's
        file cannot be moved, read, or written, when a task without a header is closed or is paused with a reason, when
        the commit fails, or when the project's folder is missing.
        """
        tasks_dir = self.tasks_dir(project_name)
        pattern = f"*/{number:04d}-*.md"
        task_file = self.task_file(project_name, number)
        current = task_file.parent.name
        if current not in ALLOWED_MOVES:
            raise PlankitError(f"{task_file} is not in a status folder.")
        if status not in ALLOWED_MOVES[current]:
            raise PlankitError(
                f"Task {number} is in `{current}` and cannot move to `{status}`. "
                f"From `{current}` a task moves to: {', '.join(ALLOWED_MOVES[current])}."
            )
        if reason is not None:
            if status != "paused":
                raise PlankitError(f"Only a move to `paused` takes a reason, not a move to `{status}`.")
            # Cc holds the control characters and most line breaks, Zl and Zp the other two that Python splits lines at.
            if any(unicodedata.category(char) in {"Cc", "Zl", "Zp"} for char in reason):
                raise PlankitError("The reason of a pause must be one line of text.")
            reason = reason.strip() or None
        closes = status == "closed"
        if closes and result is None:
            raise PlankitError(
                "A move to `closed` needs the result: `done` when the user accepted the work, "
                "or `dropped` when the user dropped the task."
            )
        if result is not None and not closes:
            raise PlankitError(f"Only a move to `closed` takes a result, not a move to `{status}`.")
        if result == "done" and current != "doing":
            raise PlankitError(
                f"Task {number} is in `{current}`, and only a task in `doing` can be closed as `done`: "
                "a task that was not in work has no result to accept."
            )
        approves = current == "planning" and status == "approved"
        edits_header = closes or reason is not None or current in {"closed", "paused"}
        old_text = new_text = None
        if edits_header or approves:
            try:
                text = task_file.read_text()
            except (OSError, UnicodeDecodeError) as e:
                raise PlankitError(f"{task_file}: {e}") from e
            if approves and Task.has_open_questions(text):
                raise PlankitError(
                    f"Task {number} has open questions, so it cannot be approved. "
                    "Answer them, and remove them from the `## Open questions` section."
                )
            if current == "closed":
                old_result = Task.result_in(text)
                if old_result is None:
                    raise PlankitError(
                        f"{task_file} names no result in its header, so plankit cannot tell where the task returns. "
                        "The user says which line the header gets: `result: done` or `result: dropped`."
                    )
                returns_to = "doing" if old_result == "done" else "new"
                if status != returns_to:
                    raise PlankitError(
                        f"Task {number} was closed as `{old_result}`, so it returns to `{returns_to}`, not to `{status}`."
                    )
            # Only the header is changed: the body of a task may hold lines that look like a header.
            end = RecordContent.header_end(text)
            if edits_header and end is not None:
                removed = (
                    ("closed:", "result:", "paused:") if current == "paused" or reason is not None else ("closed:", "result:")
                )
                lines = [line for line in text[4:end].splitlines() if not line.startswith(removed)]
                if closes:
                    lines.append(f"closed: {date.today().isoformat()}")  # noqa: DTZ011  # the user's local day is the date they expect in the task
                    lines.append(f"result: {result}")
                if reason is not None:
                    lines.append(f"paused: {reason}")
                old_text, new_text = text, "---\n" + "".join(f"{line}\n" for line in lines) + text[end + 1 :]
            elif closes or reason is not None:
                fields = "`closed` and `result`" if closes else "`paused`"
                raise PlankitError(f"{task_file} has no header for {fields}. Start it with `---`, a `created:` line, and `---`.")
        old_times = None  # only the order of `list_tasks` needs the time, so a file whose time cannot be read still moves
        with contextlib.suppress(OSError):
            old_times = task_file.stat()
        # Read before the move: after it Git shows the task as changed, deleted at the old path and new at the new one.
        # A task that was never committed is an untracked file, and it counts as changed.
        had_changes = bool(_git("status", "--porcelain", "--untracked-files=all", "--", f":(glob){pattern}", cwd=tasks_dir))
        moved_file = tasks_dir / status / task_file.name
        try:
            # Inside the `try` for its `finally`. A failure here is an OSError, so nothing is put back for it.
            moved_file.parent.mkdir(exist_ok=True)
            task_file.rename(moved_file)
            # `rename` keeps the file's time, and `list_tasks` puts a moved task first in its status by that time. The move
            # does not depend on the time, so a failure to set it is passed over.
            with contextlib.suppress(OSError):
                moved_file.touch()
            if new_text is not None:
                _replace_text(moved_file, new_text)
            if had_changes and status not in {"approved", "paused", "closed"} and current not in {"planning", "inbox"}:
                return MoveReport(task_file=moved_file, commit=None, changes_wait=True)
            commit = self.commit_tasks(project_name, [number], f"{current} -> {status}" + (f" ({result})" if closes else ""))
        except PlankitError:
            # A move without its header lines or its commit would be refused on the next try, so the task goes back with
            # its old text and the try can be repeated.
            task_file.parent.mkdir(exist_ok=True)  # a move of another session removes the folder if this task was its last
            moved_file.rename(task_file)
            if old_text is not None:
                _replace_text(task_file, old_text)
            # The old time keeps the task in its old place in `list_tasks`; only that order depends on it.
            if old_times is not None:
                with contextlib.suppress(OSError):
                    os.utime(task_file, ns=(old_times.st_atime_ns, old_times.st_mtime_ns))
            _git("reset", "--quiet", "--", f":(glob){pattern}", cwd=tasks_dir)
            raise
        except OSError as e:  # the folder or the rename failed, so the task has not moved
            raise PlankitError(f"{task_file}: {e}") from e
        finally:
            # Also after a move that failed: it may have created the folder of *status* and left it empty.
            for name in ALLOWED_MOVES:
                # `rmdir` refuses a folder that holds any file, so no task and no file of the user goes with a folder.
                # Every error is passed over: the move does not depend on the removal, and an error raised here would
                # hide the result of the move, or the error that made it fail. The next move tries the folder again.
                with contextlib.suppress(OSError):
                    (tasks_dir / name).rmdir()
        return MoveReport(task_file=moved_file, commit=commit, changes_wait=False)

    def create_task(self, project_name: str, slug: str, *, inbox: bool = False) -> Path:
        """Create a task file in the project's `new/` folder, or a finding in `inbox/`, under the next free number.

        Returns the path of the file. The number is the highest task number in all status folders and in the store's
        history of deleted files, plus one, so the number of a deleted task is not given again; calls that run at
        the same moment get different numbers. The file holds only the header with today's date. Nothing is committed,
        and nothing is written in the store's `.git` folder. Raises PlankitError when *slug* is not lowercase words or
        digits joined by hyphens, when Git cannot read the store, when a file or folder cannot be written, or when the
        project's folder is missing.
        """
        tasks_dir = self.tasks_dir(project_name)
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", slug):
            raise PlankitError(f"The slug must be lowercase words joined by hyphens, such as `fix-login-bug`, not `{slug}`.")
        try:
            return self._create_task_file(tasks_dir, project_name, slug, inbox=inbox)
        except OSError as e:  # str(e) names the file or folder that failed
            raise PlankitError(str(e)) from e

    def _create_task_file(self, tasks_dir: Path, project_name: str, slug: str, *, inbox: bool) -> Path:
        """Reserve the next free number and create the task file under it; see `create_task`. OSError is left to the caller."""
        # A reservation is a file named by the number alone, so one call at a time holds a number, whatever the slugs.
        reservations_dir = self._reservations_dir(project_name, "tasks")
        reservations_dir.mkdir(parents=True, exist_ok=True)
        while True:
            taken = [int(match[1]) for path in tasks_dir.glob("*/*.md") if (match := re.match(r"(\d+)-", path.name))]
            # A reservation that a killed call left behind counts as taken: its number is skipped and blocks nothing.
            taken += [int(path.name) for path in reservations_dir.iterdir()]
            # Read after the reservations: `delete_task` holds one from before the file goes until after the commit,
            # so a deleted number is in the folders, in the reservations, or in the history. `git log` fails while
            # `HEAD` has no commit; with `--ignore-missing`, `rev-list` prints nothing for it instead.
            if _git("rev-list", "--max-count=1", "--ignore-missing", "HEAD", cwd=tasks_dir):
                # `-z` gives each path without quotes, also one with letters outside ASCII.
                history = _git("log", "--format=", "--name-only", "-z", "--diff-filter=D", "--", ".", cwd=tasks_dir)
                taken += [int(match[1]) for path in history.split("\0") if (match := re.search(r"/(\d+)-[^/]*\.md$", path))]
            number = max(taken, default=0) + 1
            reservation = reservations_dir / str(number)
            try:
                reservation.touch(exist_ok=False)
            except FileExistsError:
                continue
            try:
                # Another call may have created this task and dropped its reservation after the numbers were read.
                if any(tasks_dir.glob(f"*/{number:04d}-*.md")):
                    continue
                task_file = tasks_dir / ("inbox" if inbox else "new") / f"{number:04d}-{slug}.md"
                task_file.parent.mkdir(exist_ok=True)
                task_file.write_text(f"---\ncreated: {date.today().isoformat()}\n---\n")  # noqa: DTZ011  # the user's local day is the date they expect in the task
                return task_file
            finally:
                reservation.unlink()

    def rename_task(self, project_name: str, number: int, slug: str) -> Path:
        """Replace the words after the number in the name of the numbered task's file, and return the new path.

        The text, the number, and the status stay. Nothing is committed: the next commit of the task takes the new name.
        The file gets the time of the rename, so `list_tasks` lists the task first in its status. Raises
        PlankitError when *slug* is not lowercase words or digits joined by hyphens, when the task does not exist, when
        its number has more than one file, when the file cannot be renamed, or when the project's folder is missing.
        """
        task_file = self.task_file(project_name, number)
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", slug):
            raise PlankitError(f"The slug must be lowercase words joined by hyphens, such as `fix-login-bug`, not `{slug}`.")
        try:
            renamed_file = task_file.rename(task_file.with_name(f"{number:04d}-{slug}.md"))
        except OSError as e:
            raise PlankitError(f"{task_file}: {e}") from e
        # Only the order of `list_tasks` depends on the time, so a failure to set it is passed over.
        with contextlib.suppress(OSError):
            renamed_file.touch()
        return renamed_file

    def delete_task(self, project_name: str, number: int, *, reason: str | None = None) -> DeleteReport:  # noqa: PLR0915  # one deletion and its rollback share the task's text, the old texts of the changed tasks, and the pathspecs
        """Delete the numbered finding of the project, or its task in `new`, `planning`, or `paused`, and commit the deletion.

        A task in `approved` or `doing` holds the user's approval or work in progress, and a closed task is a record of
        the past: none of them is deleted. The task's uncommitted text is committed first, so the store's history keeps
        the text. The deletion also removes the number from the `refs` line of every task outside `closed`. One commit
        holds the deletion and each of these tasks that had no uncommitted change before; a task that had one keeps its
        new `refs` uncommitted, for the user to read with the rest. *reason* is the body of that commit's message,
        where `task_file` finds it when the number is asked for later; a reason that is empty after its spaces are
        stripped is no reason. Both commits are pushed as `commit_tasks` does it. When the deletion fails, the task and
        the `refs` lines are put back; the commit of the text stays. The task's status folder is removed when it is
        left empty. Raises PlankitError when the task does not exist, when its status does not allow a deletion, when
        the reason is more than one line, when a task file cannot be read, written, or deleted, when the number cannot
        be reserved, when a commit fails, or when the project's folder is missing.
        """
        tasks_dir = self.tasks_dir(project_name)
        task_file = self.task_file(project_name, number)
        status = task_file.parent.name
        if status not in {"inbox", "new", "planning", "paused"}:
            raise PlankitError(
                f"Task {number} is in `{status}`: only a finding, or a task in `new`, `planning`, or `paused`, can be deleted. "
                + ("A closed task stays as a record." if status == "closed" else "Only the user's word closes it as `dropped`.")
            )
        if reason is not None:
            # Cc holds the control characters and most line breaks, Zl and Zp the other two that Python splits lines at.
            if any(unicodedata.category(char) in {"Cc", "Zl", "Zp"} for char in reason):
                raise PlankitError("The reason of a deletion must be one line of text.")
            reason = reason.strip() or None
        try:
            task_text = task_file.read_bytes()
        except OSError as e:
            raise PlankitError(f"{task_file}: {e}") from e
        pattern = f":(glob)*/{number:04d}-*.md"
        try:
            # The task's text as it is now goes into the history first, so a deletion by mistake can be undone. The
            # report of this commit is dropped: a push that failed here is made by the push of the deletion.
            self._commit(project_name, "tasks", [number], [pattern], "saved before deletion")
        except PlankitError:
            _git("reset", "--quiet", "--", pattern, cwd=tasks_dir)
            raise
        # While the file is gone and its deletion is not committed yet, only this reservation tells `create_task` that
        # the number is taken. Without it, another session could take the number, and the commit below would hold its task.
        reservations_dir = self._reservations_dir(project_name, "tasks")
        reservation = reservations_dir / str(number)
        try:
            reservations_dir.mkdir(parents=True, exist_ok=True)
            reservation.touch()
        except OSError as e:
            raise PlankitError(f"{reservation}: {e}") from e
        pathspecs = [pattern]  # what the commit of the deletion takes
        old_texts: dict[Path, str] = {}  # each task whose `refs` line lost the number, with its text from before
        refs_removed, refs_wait = [], []
        try:
            try:
                task_file.unlink()
            except OSError as e:
                raise PlankitError(f"{task_file}: {e}") from e
            try:
                for other_file in sorted(tasks_dir.glob("*/*.md")):
                    match = re.match(r"(\d+)-", other_file.name)
                    if match is None or other_file.parent.name == "closed":
                        continue
                    try:
                        old_text = other_file.read_text()
                    except (OSError, UnicodeDecodeError) as e:
                        raise PlankitError(f"{other_file}: {e}") from e
                    new_text = Task.without_ref(old_text, number)
                    if new_text is None:
                        continue
                    other_pattern = f":(glob)*/{match[1]}-*.md"
                    # Asked before the `refs` line changes: after that every such task has a change.
                    if _has_changes(tasks_dir, other_pattern):
                        refs_wait.append(int(match[1]))
                    else:
                        pathspecs.append(other_pattern)
                    _replace_text(other_file, new_text)
                    old_texts[other_file] = old_text
                    refs_removed.append(int(match[1]))
                _git("add", "--all", "--", *pathspecs, cwd=tasks_dir)
                message = f"{project_name}: task {number}: {status} -> deleted" + (f"\n\n{reason}" if reason else "")
                commit = self._commit_paths(tasks_dir, pathspecs, message)
            except PlankitError:
                task_file.parent.mkdir(exist_ok=True)
                task_file.write_bytes(task_text)
                for other_file, old_text in old_texts.items():
                    _replace_text(other_file, old_text)
                _git("reset", "--quiet", "--", *pathspecs, cwd=tasks_dir)
                raise
        finally:
            reservation.unlink(missing_ok=True)
            # `rmdir` refuses a folder that holds any file; the deletion does not depend on the removal.
            with contextlib.suppress(OSError):
                task_file.parent.rmdir()
        return DeleteReport(commit=commit, refs_removed=tuple(refs_removed), refs_wait=tuple(refs_wait))

    def procedure_file(self, project_name: str, number: int) -> Path:
        """Return the file of the numbered procedure of the project.

        Raises PlankitError when the procedure does not exist, when its number has more than one file, or when the
        project's folder is missing.
        """
        procedures_dir = self.procedures_dir(project_name)
        procedure_files = sorted(procedures_dir.glob(f"{number:04d}-*.md"))
        if not procedure_files:
            raise PlankitError(f"Procedure {number} is not in {procedures_dir}.")
        if len(procedure_files) > 1:
            raise PlankitError(
                f"Procedure {number} has more than one file: {', '.join(map(str, procedure_files))}. Leave one of them."
            )
        return procedure_files[0]

    def create_procedure(self, project_name: str, slug: str) -> Path:
        """Create an empty procedure file for the project under the next free number, and return its path.

        The number is the highest number among the project's procedures, plus one. The procedures are counted apart
        from the tasks, so a procedure and a task may have the same number. Calls that run at the same moment get
        different numbers. Nothing is committed, and nothing is written in the store's `.git` folder. Raises
        PlankitError when *slug* is not lowercase words or digits joined by hyphens, when a file or folder cannot be
        written, or when the project's folder is missing.
        """
        procedures_dir = self.procedures_dir(project_name)
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", slug):
            raise PlankitError(f"The slug must be lowercase words joined by hyphens, such as `study-other-tools`, not `{slug}`.")
        reservations_dir = self._reservations_dir(project_name, "procedures")
        try:
            reservations_dir.mkdir(parents=True, exist_ok=True)
            while True:
                taken = [int(match[1]) for path in procedures_dir.glob("*.md") if (match := re.match(r"(\d+)-", path.name))]
                # A reservation that a killed call left behind counts as taken: its number is skipped and blocks nothing.
                taken += [int(path.name) for path in reservations_dir.iterdir()]
                number = max(taken, default=0) + 1
                # A reservation is a file named by the number alone, so one call at a time holds a number, whatever the slugs.
                reservation = reservations_dir / str(number)
                try:
                    reservation.touch(exist_ok=False)
                except FileExistsError:
                    continue
                try:
                    # Another call may have created this procedure and dropped its reservation after the numbers were read.
                    if any(procedures_dir.glob(f"{number:04d}-*.md")):
                        continue
                    procedure_file = procedures_dir / f"{number:04d}-{slug}.md"
                    procedure_file.touch(exist_ok=False)
                    return procedure_file
                finally:
                    reservation.unlink()
        except OSError as e:  # str(e) names the file or folder that failed
            raise PlankitError(str(e)) from e

    def commit_procedures(self, project_name: str, numbers: Sequence[int], message: str) -> CommitReport | None:
        """Commit the changes in the numbered procedures of the project to the store's history; nothing else is touched.

        The commit message is the project's name, the procedure numbers, and *message*. The commit is pushed as
        `commit_tasks` does it. Returns None when none of the procedures has changed; nothing is pushed then. Raises
        PlankitError when no number is given, when a procedure does not exist, when its number has more than one file,
        or when the project's folder is missing.
        """
        if not numbers:
            raise PlankitError("Give the numbers of the procedures to commit.")
        # `literal`: the name of a file that the user renamed by hand may hold glob characters.
        pathspecs = [f":(literal){self.procedure_file(project_name, number).name}" for number in numbers]
        return self._commit(project_name, "procedures", numbers, pathspecs, message)

    def commit_entries(self, project_name: str, entries: Entries, message: str) -> CommitReport | None:
        """Commit the project's rejected ideas or rules to the store's history: the whole file, also an entry of another session.

        The commit message is the project's name, `rejected ideas` or `rules`, and *message*. The commit is pushed as
        `commit_tasks` does it. Returns None when the file has not changed, also when the project never had one;
        nothing is pushed then. Raises PlankitError when the project's folder is missing.
        """
        file = self.entries_file(project_name, entries)
        pathspec = f":(literal){file.name}"
        # `git add` fails on a pathspec that matches nothing on disk or in the index: a file that never existed, or one
        # whose deletion is staged already, by a commit that failed after it.
        if file.exists() or _git("ls-files", "--", pathspec, cwd=file.parent):
            _git("add", "--all", "--", pathspec, cwd=file.parent)
        name = "rejected ideas" if entries == "rejected" else "rules"
        return self._commit_paths(file.parent, [pathspec], f"{project_name}: {name}: {message}")

    def tags(self) -> dict[str, str]:
        """Return the tags an agent may put on a task, each with the description that tells when it fits.

        The list is the system tags of plankit and the user's tags from the config file. A user's tag replaces the
        system tag of the same name.
        """
        return SYSTEM_TAGS | self.config.tags

    @staticmethod
    def skill_text(part: SkillPart | None = None) -> str:
        """Return the skill that teaches an agent to work with the tasks, or one *part* of it, as this version of plankit has it.

        The text has no frontmatter: an agent gets it through the stub that `install_skill_stub` writes, and the stub
        carries the skill's name and description.
        """
        return _skill_file("skill.md" if part is None else f"{part}.md")

    @staticmethod
    def install_skill_stub(skills_dir: Path, *, force: bool = False) -> SkillStubReport:
        """Write the stub of the skill as `plankit/SKILL.md` in *skills_dir*, the folder where one agent keeps its skills.

        The stub holds the skill's name and description, and tells the agent to take the text from `plankit skill show`,
        so the agent follows the skill of the installed plankit. *skills_dir* is created when it is missing. The same
        stub that is already there stays untouched, with any file beside it. Anything else at `plankit` in *skills_dir*
        is replaced only with *force*: a link is removed and never written through, and a folder goes with all its
        files. An empty folder there is no obstacle. Raises PlankitError that names what is there when *force* is not
        set, and when a file or a folder cannot be listed, removed, or written.
        """
        skill_dir = skills_dir / "plankit"
        stub_file = skill_dir / "SKILL.md"
        stub = _skill_file("stub.md")
        try:
            obstacle = None
            if skill_dir.is_symlink():
                obstacle = f"{skill_dir} is a link to {skill_dir.readlink()}"
            elif skill_dir.is_dir():
                if stub_file.is_symlink():
                    obstacle = f"{stub_file} is a link to {stub_file.readlink()}"
                elif stub_file.is_file():
                    # A file that cannot be read, or that is not text, is not the stub, and `force` must still replace it.
                    with contextlib.suppress(OSError, UnicodeDecodeError):
                        if stub_file.read_text() == stub:
                            return SkillStubReport(stub_file=stub_file, written=False)
                    obstacle = f"{stub_file} is not the stub of this plankit: it is your own file, or the stub of another version"
                elif stub_file.exists():
                    obstacle = f"{stub_file} is not a file"
                elif other_names := sorted(path.name for path in skill_dir.iterdir()):
                    obstacle = f"{skill_dir} holds other files: {', '.join(other_names)}"
            elif skill_dir.exists():
                obstacle = f"{skill_dir} is a file, not a folder"
            if obstacle is not None:
                if not force:
                    raise PlankitError(f"{obstacle}. To put the stub in its place, run the command again with `--force`.")
                if skill_dir.is_dir() and not skill_dir.is_symlink():
                    shutil.rmtree(skill_dir)
                else:
                    skill_dir.unlink()
            skill_dir.mkdir(parents=True, exist_ok=True)
            stub_file.write_text(stub)
        except OSError as e:
            raise PlankitError(str(e)) from e
        return SkillStubReport(stub_file=stub_file, written=True)

    def bind_session(self, session_id: str, project_name: str, number: int) -> None:
        """Record that an agent session works on the numbered task of the project; a session that has a task keeps it.

        `take_session_title` names the session from this record. The task is not checked: the caller has just found or
        moved it. Raises PlankitError when *session_id* cannot be a file name.
        """
        record = self._session_record(session_id)
        record.parent.mkdir(parents=True, exist_ok=True)
        # Exclusive creation: the first task of a session wins, also between commands that run at the same moment.
        with contextlib.suppress(FileExistsError), record.open("x") as file:
            file.write(f"{number}\n{project_name}")

    def take_session_title(self, session_id: str) -> str | None:
        """Return the title for an agent session from the task it works on, once: the task's number and heading.

        None for a session without a task, for one that has got its title, for one whose task has no file now, and
        while the task has no heading; in the last case a later call tries again. A task without a file, such as a
        deleted one, also takes its record with it: a hook would otherwise fail on every message of the session, and a
        later task of the session can still name it. Raises PlankitError when *session_id* cannot be a file name, when
        the record is damaged, when the task's number has more than one file, or when the project's folder is missing.
        """
        record = self._session_record(session_id)
        try:
            text = record.read_text()
        except FileNotFoundError:
            return None
        if not text:
            return None
        number_text, _, project_name = text.partition("\n")
        if not number_text.isdecimal() or not project_name:
            raise PlankitError(f"{record} is not a session record.")
        number = int(number_text)
        if not any(self.tasks_dir(project_name).glob(f"*/{number:04d}-*.md")):
            record.unlink(missing_ok=True)
            return None
        heading = Task.heading_in(self.task_file(project_name, number).read_text())
        if not heading:
            return None
        # The emptied record stays, so that no later task of the session gives a second title.
        record.write_text("")
        return f"{number_text}: {heading}"

    def _reservations_dir(self, project_name: str, records: Records) -> Path:
        """Return the folder where the numbers of the project's tasks, or of its procedures, are held while a call works on them.

        `create_task` and `delete_task` hold the numbers of tasks, and `create_procedure` those of procedures. The
        two have folders of their own: a task and a procedure may have the same number.
        It is outside `.git`: a sandbox such as Codex's keeps `.git` read-only also in a writable store. plankit never
        commits the folder; while it holds a file, the store's Git status shows it unless the store ignores it.
        """
        return self.store_dir / ".numbers" / project_name / records

    def _session_record(self, session_id: str) -> Path:
        """Return the file that holds the task of an agent session; raises PlankitError when *session_id* cannot be a file name.

        The records are kept inside `.git`, where the store's Git status does not show them.
        """
        if not re.fullmatch(r"[A-Za-z0-9_-]+", session_id):
            raise PlankitError(f"`{session_id}` is not a session id.")
        return self.store_dir / ".git" / "plankit-sessions" / session_id


def _skill_file(name: str) -> str:
    """Return the text of one file of the skill, which is kept inside the package, in its `skill` folder."""
    return (resources.files("plankit") / "skill" / name).read_text()


def _replace_text(file: Path, text: str) -> None:
    """Give *file* a new text in one step: a write that fails leaves the old text whole. Raises PlankitError when it fails."""
    # The name starts with a dot and does not end in `.md`, so no search for tasks finds a copy that a killed call left.
    temp_file = file.with_name(f".{file.name}.tmp")
    try:
        temp_file.write_text(text)
        temp_file.replace(file)
    except OSError as e:
        temp_file.unlink(missing_ok=True)
        raise PlankitError(f"{file}: {e}") from e


def _diff_with_head(folder: Path, committed_path: str, file: Path, text: str) -> tuple[DiffLine, ...] | None:
    """Compare *text* of *file* with its text in the store's last commit, line by line.

    The committed file is the one under *folder* whose path from *folder* matches the regular expression
    *committed_path*. None when the lines are the same, or when the last commit has no such file. Raises PlankitError,
    with *file* in the message, when the committed text is not text.
    """
    # These Git commands read only the history, never the index, so none takes the store's index lock from a commit of
    # another session. `ls-tree` fails while `HEAD` has no commit, so that case is asked first: with
    # `--ignore-missing`, `rev-list` prints nothing for it and does not fail.
    if not _git("rev-list", "--max-count=1", "--ignore-missing", "HEAD", cwd=folder):
        return None
    # In a subfolder, `ls-tree` lists only that folder, with paths from it. `-z` gives each path without quotes.
    entries = _git("ls-tree", "-r", "-z", "HEAD", cwd=folder).split("\0")
    committed_file = rf"\d+ blob ([0-9a-f]+)\t{committed_path}"
    match = next(filter(None, (re.fullmatch(committed_file, entry) for entry in entries)), None)
    if match is None:
        return None
    try:
        committed_text = _git("cat-file", "blob", match[1], cwd=folder)
    except UnicodeDecodeError as e:  # the commit may hold bytes that are not text, also when the file now is
        raise PlankitError(f"{file}: its text in the last commit cannot be read: {e}") from e
    # Compared by lines: a text that differs only in its last line break has no line to show as changed.
    if committed_text.splitlines() == text.splitlines():
        return None
    return DiffLine.between(committed_text, text)


def _has_changes(folder: Path, pathspec: str) -> bool:
    """Return whether the store has uncommitted changes at *pathspec*, a pathspec from *folder*, new files included."""
    # `--no-optional-locks`: a plain status may take the store's index lock, and a commit of another session then fails.
    return bool(_git("--no-optional-locks", "status", "--porcelain", "--untracked-files=all", "--", pathspec, cwd=folder))


def _git(*args: str, cwd: Path, timeout: float | None = None) -> str:
    """Run Git in *cwd* and return what it printed; raises PlankitError with Git's message when Git fails.

    Git that has not finished in *timeout* seconds is stopped, and that is a failure too. Git's own question for a
    password is switched off, so Git fails instead of waiting for an answer. SSH may still ask for a passphrase.
    """
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    try:
        result = subprocess.run(["git", *args], cwd=cwd, env=env, capture_output=True, text=True, check=False, timeout=timeout)  # noqa: S603, S607  # arguments go as a list, never through a shell; Git comes from PATH like any user tool
    except subprocess.TimeoutExpired as e:
        raise PlankitError(f"Git did not finish in {timeout:g} seconds.") from e
    if result.returncode != 0:
        raise PlankitError(result.stderr.strip())
    return result.stdout
