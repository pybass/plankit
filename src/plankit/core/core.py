"""The application core: the plan store and every operation on it, in one class."""

import contextlib
import os
import re
import shutil
import subprocess
from collections.abc import Sequence
from datetime import date
from importlib import resources
from pathlib import Path

from plankit.core.errors import PlankitError
from plankit.core.models import (
    CommitReport,
    Config,
    DiffLine,
    InitReport,
    MoveReport,
    Plan,
    PlanContent,
    SkillPart,
    SkillStubReport,
    Status,
)

# The statuses a plan may move to from each status. Keyed by `str`: the current status is read from a folder's name.
ALLOWED_MOVES: dict[str, tuple[Status, ...]] = {
    "new": ("planning", "doing", "cancelled"),
    "planning": ("approved", "new", "cancelled"),
    "approved": ("doing", "planning", "cancelled"),
    "doing": ("done", "planning", "cancelled"),
    "done": ("doing",),
    "cancelled": ("new",),
}

# The tags that come with plankit, for every store; see `Core.tags`.
SYSTEM_TAGS = {
    "bug": (
        "Something that exists works wrong: it fails, or it does not do what the docs or an earlier decision say. "
        "A missing ability, or a wish to change a design, is not a bug."
    ),
}


class Core:
    """The application without an interface: owns the plan store and every operation on it.

    The store is one Git repository with the plans of all projects, one folder per project under `projects/`.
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

        The main checkout names the project, so every Git worktree of a project shares its plans.
        """
        # Git lists the main checkout first.
        main_checkout = _git("worktree", "list", "--porcelain", cwd=directory).splitlines()[0].removeprefix("worktree ")
        return Path(main_checkout).name

    def plans_dir(self, project_name: str) -> Path:
        """Return the folder with the project's plans; raises PlankitError when it is missing.

        Never created here: a renamed project must not quietly get an empty set of plans.
        """
        plans_dir = self.projects_dir / project_name
        if not plans_dir.is_dir():
            raise PlankitError(
                f"{plans_dir} does not exist. Run `plankit init` in a new project; "
                f"after the project was renamed, rename its old folder in {self.projects_dir}."
            )
        return plans_dir

    def plan_file(self, project_name: str, number: int) -> Path:
        """Return the file of the numbered plan of the project, whatever its status.

        Raises PlankitError when the plan does not exist, when its number has more than one file, or when the folder
        with the project's plans is missing.
        """
        plans_dir = self.plans_dir(project_name)
        plan_files = sorted(plans_dir.glob(f"*/{number:04d}-*.md"))
        if not plan_files:
            raise PlankitError(f"Plan {number} is not in {plans_dir}.")
        if len(plan_files) > 1:
            raise PlankitError(f"Plan {number} has more than one file: {', '.join(map(str, plan_files))}. Leave one of them.")
        return plan_files[0]

    def project_names(self) -> list[str]:
        """Return the names of the projects that have a folder in the store, sorted; empty when the store has none."""
        if not self.projects_dir.is_dir():
            return []
        return sorted(path.name for path in self.projects_dir.iterdir() if path.is_dir())

    def list_plans(self, project_name: str) -> list[Plan]:
        """Return every plan of the project by status, the plans in work first, and the latest change first inside a status.

        The time of a plan's last change is the time its file was last saved: an edit, also one that is not committed,
        and a move by `move_plan`. Plans saved at the same moment go by number, the highest first.
        Each plan says whether the store has uncommitted changes in it. A file that is not named as a plan is left out.
        A plan with no heading, or with a file that cannot be read, has its slug as the title.
        Raises PlankitError when the folder with the project's plans is missing, or when Git cannot read the store.
        """
        plans_dir = self.plans_dir(project_name)
        # `--no-optional-locks`: a plain status may take the store's index lock, and a commit of another session then fails.
        # `-z` gives each path without quotes. A plan that changed its status gives two entries, and the second is a bare path.
        entries = _git("--no-optional-locks", "status", "--porcelain", "-z", "--untracked-files=all", "--", ".", cwd=plans_dir)
        changed = {int(match[1]) for entry in entries.split("\0") if (match := re.search(r"/(\d+)-[^/]*\.md$", entry))}
        plans = []
        # What is in work comes first, then the statuses from the nearest to the work to the farthest; closed plans come last.
        statuses: tuple[Status, ...] = ("doing", "approved", "planning", "new", "done", "cancelled")
        for status in statuses:
            plans_of_status = []
            for plan_file in (plans_dir / status).glob("*.md"):
                match = re.fullmatch(r"(\d+)-(.+)\.md", plan_file.name)
                if not match:
                    continue
                saved_at = 0  # a file whose time cannot be read goes last in its status
                try:
                    saved_at = plan_file.stat().st_mtime_ns
                    title = Plan.heading_in(plan_file.read_text()) or match[2]
                except FileNotFoundError:
                    continue  # another session moved the plan after the folder was listed; the next call finds it
                except OSError, UnicodeDecodeError:
                    title = match[2]  # the plan is listed all the same; `read_plan` says why its file cannot be read
                number = int(match[1])
                plan = Plan(number=number, status=status, title=title, file=plan_file, changed=number in changed)
                plans_of_status.append((saved_at, plan))
            plans += [plan for _, plan in sorted(plans_of_status, key=lambda item: (item[0], item[1].number), reverse=True)]
        return plans

    def read_plan(self, project_name: str, number: int) -> PlanContent:
        """Read the numbered plan of the project from disk, wherever its file is now, as its header and its Markdown.

        The plan also comes with the diff of its whole file against its text in the store's last commit. That text is
        found by the plan's number, so a plan that was moved without a commit is compared with its text in the old
        status folder, not shown as a new file. The plan also says whether the store has uncommitted changes in it, as
        Git sees them at this moment. Raises PlankitError when the plan does not exist, when its number has
        more than one file, when the file or its text in the last commit cannot be read, when Git cannot read the
        store, or when the folder with the project's plans is missing.
        """
        plans_dir = self.plans_dir(project_name)
        plan_file = self.plan_file(project_name, number)
        try:
            text = plan_file.read_text()
        except (OSError, UnicodeDecodeError) as e:  # another session may move the plan between the search and the reading
            raise PlankitError(f"{plan_file}: {e}") from e
        header, body = "", text
        if (end := PlanContent.header_end(text)) is not None:
            header, body = text[4:end], text[end + 5 :]
        diff = None
        # These Git commands read only the history, never the index, so none takes the store's index lock from a commit
        # of another session. `ls-tree` fails while `HEAD` has no commit, so that case is asked first: with
        # `--ignore-missing`, `rev-list` prints nothing for it and does not fail.
        if _git("rev-list", "--max-count=1", "--ignore-missing", "HEAD", cwd=plans_dir):
            # In a subfolder, `ls-tree` lists only that folder, with paths from it. `-z` gives each path without quotes.
            entries = _git("ls-tree", "-r", "-z", "HEAD", cwd=plans_dir).split("\0")
            committed_file = rf"\d+ blob ([0-9a-f]+)\t[^/]+/{number:04d}-[^/]*\.md"
            if match := next(filter(None, (re.fullmatch(committed_file, entry) for entry in entries)), None):
                try:
                    committed_text = _git("cat-file", "blob", match[1], cwd=plans_dir)
                except UnicodeDecodeError as e:  # the commit may hold bytes that are not text, also when the file now is
                    raise PlankitError(f"{plan_file}: its text in the last commit cannot be read: {e}") from e
                # Compared by lines: a text that differs only in its last line break has no line to show as changed.
                if committed_text.splitlines() != text.splitlines():
                    diff = DiffLine.between(committed_text, text)
        # `--no-optional-locks`: a plain status may take the store's index lock, and a commit of another session then fails.
        pathspec = f":(glob)*/{number:04d}-*.md"
        status = _git("--no-optional-locks", "status", "--porcelain", "--untracked-files=all", "--", pathspec, cwd=plans_dir)
        return PlanContent(file=plan_file, header=header, body=body, diff=diff, changed=bool(status))

    def init_project(self, project_name: str) -> InitReport:
        """Create the folder for the project's plans, and the store itself when it is missing; what exists stays as it is."""
        store_created = not (self.store_dir / ".git").exists()
        if store_created:
            self.store_dir.mkdir(exist_ok=True)
            _git("init", "--quiet", cwd=self.store_dir)
        plans_dir = self.projects_dir / project_name
        plans_dir_created = not plans_dir.is_dir()
        if plans_dir_created:
            plans_dir.mkdir(parents=True)
        return InitReport(plans_dir=plans_dir, store_created=store_created, plans_dir_created=plans_dir_created)

    def commit_plans(self, project_name: str, plan_numbers: Sequence[int], message: str) -> CommitReport | None:
        """Commit the changes in the numbered plans of the project to the store's history; no other plan is touched.

        A plan that changed its status is committed at both its old and its new path. The commit message is the
        project's name, the plan numbers, and *message*. When the store has a remote, the store's history is then
        pushed to it. A failed push is reported, never raised: the commit stays, and the next push carries it too.
        Returns None when none of the plans has changed; nothing is pushed then. Raises PlankitError when no number is
        given, when a plan does not exist, or when the folder with the project's plans is missing.
        """
        plans_dir = self.plans_dir(project_name)
        if not plan_numbers:
            raise PlankitError("Give the numbers of the plans to commit.")
        pathspecs = []
        for number in plan_numbers:
            pattern = f"*/{number:04d}-*.md"
            if not any(plans_dir.glob(pattern)):
                raise PlankitError(f"Plan {number} is not in {plans_dir}.")
            pathspecs.append(f":(glob){pattern}")
        # Git resolves a pathspec from its working folder, so the project's name, which may hold glob characters,
        # stays out of the pattern.
        _git("add", "--all", "--", *pathspecs, cwd=plans_dir)
        if not _git("diff", "--cached", "--name-only", "--", *pathspecs, cwd=plans_dir):
            return None
        subject = f"{project_name}: plan{'s' if len(plan_numbers) > 1 else ''} {', '.join(map(str, plan_numbers))}: {message}"
        # The paths keep changes that another session or project has staged out of this commit.
        summary = _git("commit", "--message", subject, "--", *pathspecs, cwd=plans_dir).strip()
        push_error = None
        if _git("remote", cwd=self.store_dir):
            try:
                # A remote that does not answer must not hold the command, and the agent that runs it, for minutes.
                _git("push", "--quiet", cwd=self.store_dir, timeout=30)
            except PlankitError as e:
                push_error = str(e)
        return CommitReport(summary=summary, push_error=push_error)

    def move_plan(self, project_name: str, number: int, status: Status) -> MoveReport:  # noqa: PLR0915  # one move and its rollback share the old path, text, and time
        """Move the numbered plan of the project to the folder of *status*, and commit it when the rules of a commit say so.

        A move to `done` or `cancelled` writes `closed` with today's date as the last line of the plan's header, and a
        move out of them removes that line. The moved file gets the time of the move, so `list_plans` lists the plan
        first in its new status. A move to `approved`, `done`, or `cancelled`, and the move from `planning`
        to `new`, is the user's word, so it is always committed, with the plan's uncommitted text. The agent cuts the
        plan only after the move from `planning` to `new`, so the commit of that move keeps the full text in the store's
        history. Any other move is committed only when the plan had no uncommitted change; a plan that had one is moved
        and left uncommitted, for the user to read. `commit_plans` makes and pushes the commit, with the status change as the
        message. When the header cannot be written or the commit fails, the plan is put back where it was, with its old
        text and time. After the move, also when the plan was put back, every status folder of the project that is empty is
        removed, so a folder is gone when its last plan leaves it; a folder that holds any file, or that cannot be
        removed, stays. A move that is refused removes nothing. Raises PlankitError when the plan does not exist, when
        its number has more than one file, when the move is not in `ALLOWED_MOVES`, when the plan's text cannot be read
        or written for `closed`, when a plan without a header moves to `done` or `cancelled`, when the commit fails, or
        when the folder with the project's plans is missing.
        """
        plans_dir = self.plans_dir(project_name)
        pattern = f"*/{number:04d}-*.md"
        plan_file = self.plan_file(project_name, number)
        current = plan_file.parent.name
        if current not in ALLOWED_MOVES:
            raise PlankitError(f"{plan_file} is not in a status folder.")
        if status not in ALLOWED_MOVES[current]:
            raise PlankitError(
                f"Plan {number} is in `{current}` and cannot move to `{status}`. "
                f"From `{current}` a plan moves to: {', '.join(ALLOWED_MOVES[current])}."
            )
        closes = status in {"done", "cancelled"}
        old_text = new_text = None
        if closes or current in {"done", "cancelled"}:
            try:
                text = plan_file.read_text()
            except (OSError, UnicodeDecodeError) as e:
                raise PlankitError(f"{plan_file}: {e}") from e
            # Only the header is changed: the body of a plan may hold lines that look like a header.
            if (end := PlanContent.header_end(text)) is not None:
                lines = [line for line in text[4:end].splitlines() if not line.startswith("closed:")]
                if closes:
                    lines.append(f"closed: {date.today().isoformat()}")  # noqa: DTZ011  # the user's local day is the date they expect in the plan
                old_text, new_text = text, "---\n" + "".join(f"{line}\n" for line in lines) + text[end + 1 :]
            elif closes:
                raise PlankitError(f"{plan_file} has no header for `closed`. Start it with `---`, a `created:` line, and `---`.")
        old_times = None  # only the order of `list_plans` needs the time, so a file whose time cannot be read still moves
        with contextlib.suppress(OSError):
            old_times = plan_file.stat()
        # Read before the move: after it Git shows the plan as changed, deleted at the old path and new at the new one.
        # A plan that was never committed is an untracked file, and it counts as changed.
        had_changes = bool(_git("status", "--porcelain", "--untracked-files=all", "--", f":(glob){pattern}", cwd=plans_dir))
        moved_file = plans_dir / status / plan_file.name
        try:
            # Inside the `try` for its `finally`. A failure here is an OSError, so nothing is put back for it.
            moved_file.parent.mkdir(exist_ok=True)
            plan_file.rename(moved_file)
            # `rename` keeps the file's time, and `list_plans` puts a moved plan first in its status by that time. The move
            # does not depend on the time, so a failure to set it is passed over.
            with contextlib.suppress(OSError):
                moved_file.touch()
            if new_text is not None:
                _replace_text(moved_file, new_text)
            if had_changes and status not in {"approved", "done", "cancelled"} and (current, status) != ("planning", "new"):
                return MoveReport(plan_file=moved_file, commit=None, changes_wait=True)
            commit = self.commit_plans(project_name, [number], f"{current} -> {status}")
        except PlankitError:
            # A move without its `closed` line or its commit would be refused on the next try, so the plan goes back with
            # its old text and the try can be repeated.
            plan_file.parent.mkdir(exist_ok=True)  # a move of another session removes the folder if this plan was its last
            moved_file.rename(plan_file)
            if old_text is not None:
                _replace_text(plan_file, old_text)
            # The old time keeps the plan in its old place in `list_plans`; only that order depends on it.
            if old_times is not None:
                with contextlib.suppress(OSError):
                    os.utime(plan_file, ns=(old_times.st_atime_ns, old_times.st_mtime_ns))
            _git("reset", "--quiet", "--", f":(glob){pattern}", cwd=plans_dir)
            raise
        finally:
            # Also after a move that failed: it may have created the folder of *status* and left it empty.
            for name in ALLOWED_MOVES:
                # `rmdir` refuses a folder that holds any file, so no plan and no file of the user goes with a folder.
                # Every error is passed over: the move does not depend on the removal, and an error raised here would
                # hide the result of the move, or the error that made it fail. The next move tries the folder again.
                with contextlib.suppress(OSError):
                    (plans_dir / name).rmdir()
        return MoveReport(plan_file=moved_file, commit=commit, changes_wait=False)

    def create_plan(self, project_name: str, slug: str) -> Path:
        """Create a plan file in the project's `new/` folder under the next free number and return its path.

        The number is the highest plan number in all status folders plus one; calls that run at the same moment get
        different numbers. The file holds only the header with today's date. Nothing is committed. Raises PlankitError
        when *slug* is not lowercase words or digits joined by hyphens, or when the folder with the project's plans is
        missing.
        """
        plans_dir = self.plans_dir(project_name)
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", slug):
            raise PlankitError(f"The slug must be lowercase words joined by hyphens, such as `fix-login-bug`, not `{slug}`.")
        # A reservation is a file named by the number alone, so one call at a time holds a number, whatever the slugs.
        # It is kept inside `.git`, where the store's Git status does not show it.
        reservations_dir = self.store_dir / ".git" / "plankit-numbers" / project_name
        reservations_dir.mkdir(parents=True, exist_ok=True)
        while True:
            taken = [int(match[1]) for path in plans_dir.glob("*/*.md") if (match := re.match(r"(\d+)-", path.name))]
            # A reservation that a killed call left behind counts as taken: its number is skipped and blocks nothing.
            taken += [int(path.name) for path in reservations_dir.iterdir()]
            number = max(taken, default=0) + 1
            reservation = reservations_dir / str(number)
            try:
                reservation.touch(exist_ok=False)
            except FileExistsError:
                continue
            try:
                # Another call may have created this plan and dropped its reservation after the numbers were read.
                if any(plans_dir.glob(f"*/{number:04d}-*.md")):
                    continue
                plan_file = plans_dir / "new" / f"{number:04d}-{slug}.md"
                plan_file.parent.mkdir(exist_ok=True)
                plan_file.write_text(f"---\ncreated: {date.today().isoformat()}\n---\n")  # noqa: DTZ011  # the user's local day is the date they expect in the plan
                return plan_file
            finally:
                reservation.unlink()

    def tags(self) -> dict[str, str]:
        """Return the tags an agent may put on a plan, each with the description that tells when it fits.

        The list is the system tags of plankit and the user's tags from the config file. A user's tag replaces the
        system tag of the same name.
        """
        return SYSTEM_TAGS | self.config.tags

    @staticmethod
    def skill_text(part: SkillPart | None = None) -> str:
        """Return the skill that teaches an agent to work with the plans, or one *part* of it, as this version of plankit has it.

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
        """Record that an agent session works on the numbered plan of the project; a session that has a plan keeps it.

        `take_session_title` names the session from this record. The plan is not checked: the caller has just found or
        moved it. Raises PlankitError when *session_id* cannot be a file name.
        """
        record = self._session_record(session_id)
        record.parent.mkdir(parents=True, exist_ok=True)
        # Exclusive creation: the first plan of a session wins, also between commands that run at the same moment.
        with contextlib.suppress(FileExistsError), record.open("x") as file:
            file.write(f"{number}\n{project_name}")

    def take_session_title(self, session_id: str) -> str | None:
        """Return the title for an agent session from the plan it works on, once: the plan's number and heading.

        None for a session without a plan, for one that has got its title, and while the plan has no heading; in the
        last case a later call tries again. Raises PlankitError when *session_id* cannot be a file name, when the
        record is damaged, or when the plan is no longer found.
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
        heading = Plan.heading_in(self.plan_file(project_name, int(number_text)).read_text())
        if not heading:
            return None
        # The emptied record stays, so that no later plan of the session gives a second title.
        record.write_text("")
        return f"{number_text}: {heading}"

    def _session_record(self, session_id: str) -> Path:
        """Return the file that holds the plan of an agent session; raises PlankitError when *session_id* cannot be a file name.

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
    # The name starts with a dot and does not end in `.md`, so no search for plans finds a copy that a killed call left.
    temp_file = file.with_name(f".{file.name}.tmp")
    try:
        temp_file.write_text(text)
        temp_file.replace(file)
    except OSError as e:
        temp_file.unlink(missing_ok=True)
        raise PlankitError(f"{file}: {e}") from e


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
