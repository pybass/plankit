"""TUI client: a terminal screen that shows the tasks of the store's projects, commits their changes, and moves them."""

import os
import shlex
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from itertools import groupby
from pathlib import Path
from threading import Lock
from typing import ClassVar

from rich.style import Style
from rich.table import Table
from rich.text import Text
from textual import events
from textual.app import App, ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.content import Content
from textual.notifications import SeverityLevel
from textual.screen import ModalScreen
from textual.widgets import Footer, Input, Markdown, OptionList, Static, Tree
from textual.widgets.tree import TreeNode
from textual.worker import Worker, WorkerState

from plankit.core.core import Core
from plankit.core.errors import PlankitError
from plankit.core.models import CommitReport, Result, Status, Task

type Notice = tuple[str, SeverityLevel]  # a message for the screen, with its severity


@dataclass(frozen=True, slots=True)
class MenuMove:
    """One item of the menu of moves: the letter that picks it, its text, and the status it moves the task to."""

    key: str
    label: str
    status: Status | None  # None = delete the finding
    result: Result | None = None  # the result that a move to `closed` gives the task


# The moves that the menu offers from each status: only the moves that are the user's word and need no edit of the
# task's text after them. Inside one status each letter picks one item.
MENU_MOVES: dict[str, tuple[MenuMove, ...]] = {
    "inbox": (MenuMove("n", "to new: accept the finding", "new"), MenuMove("d", "delete the finding", None)),
    "new": (MenuMove("p", "to paused", "paused"),),
    "planning": (MenuMove("a", "to approved", "approved"), MenuMove("p", "to paused", "paused")),
    "doing": (MenuMove("d", "to closed, as done", "closed", "done"),),
    "paused": (MenuMove("p", "to planning", "planning"),),
}


@dataclass(frozen=True, slots=True)
class StoreJob:
    """A change of the store that runs in a thread of the TUI: a commit, a move, or the deletion of a finding."""

    project_name: str
    number: int
    follow: bool  # after the change, the cursor goes to the task, and its status opens when it is folded


class MoveMenu(ModalScreen[MenuMove | None]):
    """A dialog with the moves of one task; gives the picked move, or None when Escape closes it.

    A letter picks its move at once, also on the Russian layout. The arrows and Enter pick one too.
    """

    BINDINGS: ClassVar[list[BindingType]] = [("escape", "cancel", "Cancel")]

    DEFAULT_CSS = """
    MoveMenu {
        align: center middle;
    }
    MoveMenu OptionList, MoveMenu OptionList:focus {
        width: 40;
        border: round $primary;
    }
    """

    # The letters of the menu on the Russian layout: the terminal sends the letter on the same key.
    RUSSIAN_LETTERS: ClassVar[dict[int, int]] = str.maketrans("тфвз", "nadp")

    def __init__(self, number: int, moves: tuple[MenuMove, ...]) -> None:
        super().__init__()
        self._number = number
        self._moves = moves

    def compose(self) -> ComposeResult:
        """Render the moves, each with its letter."""
        option_list = OptionList(*(f"{move.key}  {move.label}" for move in self._moves), markup=False)
        option_list.border_title = f"Move task {self._number}"
        yield option_list

    def on_mount(self) -> None:
        """Put the cursor on the first move: without a cursor, Enter picks nothing."""
        self.query_one(OptionList).highlighted = 0

    def on_key(self, event: events.Key) -> None:
        """A letter of a move picks it."""
        letter = (event.character or "").translate(self.RUSSIAN_LETTERS)
        if move := next((move for move in self._moves if move.key == letter), None):
            event.stop()
            self.dismiss(move)  # type: ignore[unused-awaitable]  # Textual forbids an await of dismiss in the screen's own handler

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        """Enter or a click picks the move."""
        self.dismiss(self._moves[event.option_index])  # type: ignore[unused-awaitable]  # Textual forbids an await of dismiss in the screen's own handler

    def action_cancel(self) -> None:
        """Close the dialog without a move."""
        self.dismiss(None)  # type: ignore[unused-awaitable]  # Textual forbids an await of dismiss in the screen's own handler


class PauseReason(ModalScreen[str | None]):
    """A dialog that asks why a task is paused; gives the line, which may be empty, or None when Escape closes it."""

    BINDINGS: ClassVar[list[BindingType]] = [("escape", "cancel", "Cancel")]

    DEFAULT_CSS = """
    PauseReason {
        align: center middle;
    }
    PauseReason Input {
        width: 70;
        border: round $primary;
    }
    """

    def __init__(self, number: int) -> None:
        super().__init__()
        self._number = number

    def compose(self) -> ComposeResult:
        """Render one line for the reason."""
        reason = Input(placeholder="Why? It may stay empty. Enter pauses the task.")
        reason.border_title = f"Pause task {self._number}"
        yield reason

    def on_input_submitted(self, event: Input.Submitted) -> None:
        """Enter gives the reason."""
        self.dismiss(event.value)  # type: ignore[unused-awaitable]  # Textual forbids an await of dismiss in the screen's own handler

    def action_cancel(self) -> None:
        """Close the dialog, and the task is not paused."""
        self.dismiss(None)  # type: ignore[unused-awaitable]  # Textual forbids an await of dismiss in the screen's own handler


class ProjectPicker(ModalScreen[str | None]):
    """A dialog with the projects of the store; gives the name of the chosen one, or None when Escape closes it."""

    BINDINGS: ClassVar[list[BindingType]] = [("escape", "cancel", "Cancel")]

    DEFAULT_CSS = """
    ProjectPicker {
        align: center middle;
    }
    ProjectPicker OptionList, ProjectPicker OptionList:focus {
        width: 60;
        max-height: 80%;
        border: round $primary;
    }
    """

    def __init__(self, project_names: list[str], current: str | None) -> None:
        super().__init__()
        self._project_names = project_names
        self._current = current  # the project the cursor starts on

    def compose(self) -> ComposeResult:
        """Render the list of projects."""
        # markup=False: a project's name is the name of a folder and may hold square brackets.
        option_list = OptionList(*self._project_names, markup=False)
        option_list.border_title = "Project"
        yield option_list

    def on_mount(self) -> None:
        """Put the cursor on the project that is shown now, or on the first one: without a cursor, Enter chooses nothing."""
        index = self._project_names.index(self._current) if self._current in self._project_names else 0
        self.query_one(OptionList).highlighted = index

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        """Enter or a click chooses the project."""
        self.dismiss(self._project_names[event.option_index])  # type: ignore[unused-awaitable]  # Textual forbids an await of dismiss in the screen's own handler

    def action_cancel(self) -> None:
        """Close the dialog without a choice."""
        self.dismiss(None)  # type: ignore[unused-awaitable]  # Textual forbids an await of dismiss in the screen's own handler


class TaskTree(Tree[Task | str]):
    """The list of tasks, where a node holds a status for a group of tasks, or a task.

    It draws the mark of a task with uncommitted changes in a colour of the theme, so the mark is seen in a light
    theme too.
    """

    COMPONENT_CLASSES: ClassVar[set[str]] = {"task-tree--mark"}

    DEFAULT_CSS = """
    TaskTree > .task-tree--mark {
        color: $text-warning;
    }
    """

    def render_label(self, node: TreeNode[Task | str], base_style: Style, style: Style) -> Text:
        """Colour the mark of a task with uncommitted changes; the colours of the cursor's line win over it."""
        label = super().render_label(node, base_style, style)
        if isinstance(node.data, Task) and node.data.changed:
            # The mark is the first character: the line of a task has no fold icon before its label.
            label.stylize_before(self.get_component_rich_style("task-tree--mark", partial=True), 0, 1)
        return label


class PlankitApp(App[None]):
    """The tasks of one project by status on the left, and the selected task on the right: its text, or its diff.

    It opens with the project of the working folder, or with the list of projects when that folder has no tasks in
    the store. With *task*, the cursor starts on the task of that project with this number. Every reading goes to the
    disk, so a change made by another session shows without a restart. The diff view shows the source of the whole
    task file with its uncommitted changes marked. A task with nothing to compare always shows its text. One key
    commits the uncommitted changes of the task under the cursor, another opens the menu of its moves, and another
    opens its file in the user's editor.
    """

    TITLE = "plankit"  # the title of the terminal window or tab

    # The keys that `check_action` hides come last, and the keys before them then keep their places. `e` comes first of
    # them: every task has it. `m` comes next: most tasks have a move. `C` stands before the keys of the diff: a task
    # that has a diff has something to commit too.
    # The two keys of the changes share a group, so the line of keys shows them as one entry, `[ ] Change`.
    # Each key has a second one: the letter on the same key of the Russian layout, where the terminal sends that letter.
    # The line of keys shows only the first key of an action.
    BINDINGS: ClassVar[list[BindingType]] = [
        ("p,з", "pick_project", "Project"),
        ("r,к", "reload", "Reload"),
        ("q,й", "quit", "Quit"),
        ("e,у", "edit", "Edit"),  # noqa: RUF001  # the second key is the Cyrillic letter on purpose
        ("m,ь", "move", "Move"),
        ("C,С", "commit", "Commit"),  # noqa: RUF001  # the second key is the Cyrillic letter on purpose
        ("d,в", "toggle_diff", "Diff"),
        Binding(
            "left_square_bracket,х",  # noqa: RUF001  # the second key is the Cyrillic letter on purpose
            "scroll_to_change(-1)",
            "Previous change",
            key_display="[",
            group=Binding.Group("Change"),
        ),
        Binding("right_square_bracket,ъ", "scroll_to_change(1)", "Next change", key_display="]", group=Binding.Group("Change")),
        Binding("escape", "focus_list", "Back to the list", show=False),
    ]

    CSS = """
    #tasks {
        width: 35%;
        min-width: 30;
        max-width: 70;
        border: round $foreground 20%;
        scrollbar-size-horizontal: 0;  /* no bar; the list still scrolls sideways */
    }
    #task {
        width: 1fr;
        border: round $foreground 20%;
    }
    /* A thin, pale bar: it only shows the place in a long list or task. */
    #tasks, #task {
        scrollbar-size-vertical: 1;
        scrollbar-color: $foreground 20%;
        scrollbar-background: transparent;
    }
    #tasks:focus, #task:focus {
        border: round $primary;
    }
    #header {
        padding: 0 2;
        color: $text-muted;
    }
    #diff {
        height: auto;
    }
    #diff > .removed {
        background: $error-muted;
        color: $text-error;
    }
    #diff > .added {
        background: $success-muted;
        color: $text-success;
    }
    /* An ANSI theme has no muted colours: the background would be the colour of the text. */
    #diff > .removed:ansi, #diff > .added:ansi {
        background: transparent;
    }
    """

    def __init__(self, core: Core, task: int | None = None) -> None:
        super().__init__()
        self._core = core
        self._start_task = task  # the number of the task the cursor starts on; None = the first task of the list
        self._project_name: str | None = None  # the project on the screen; None until one is chosen
        # The statuses whose tasks are folded away in the list. Not `_closed`: Textual keeps its own state under that name.
        self._folded = {"paused", "closed"}
        self._diff_view = False  # the user turned the diff view on; it holds from task to task
        self._has_diff = False  # the task in the right pane has something to compare
        self._has_changes = False  # the task in the right pane has uncommitted changes
        self._status: str | None = None  # the status of the task in the right pane, as its folder was when it was read
        self._jobs: dict[Worker[Notice], StoreJob] = {}  # the changes of the store that run now, by their workers
        self._store_lock = Lock()  # held by the job that works in the store; the others of `_jobs` wait for it
        # The task in the right pane, and whether the pane shows its diff; a change of either resets the pane's scroll.
        self._shown: tuple[int | None, bool] = (None, False)

    def compose(self) -> ComposeResult:
        """Render the list of tasks, the pane with one task as its text or as its diff, and the line of keys."""
        with Horizontal():
            yield TaskTree("", id="tasks")
            with VerticalScroll(id="task"):
                yield Static(id="header", markup=False)
                yield Markdown()
                yield Vertical(id="diff")
        yield Footer()

    def on_mount(self) -> None:
        """Set the theme from the settings, then show the project of the working folder, with the cursor on the start task.

        When that folder has no tasks in the store, ask for a project; the start task is then dropped, since its number
        belongs to the project of the working folder. A theme name in the settings that no theme has becomes a
        message, and the TUI keeps the theme it started with.
        """
        theme = self._core.config.tui.theme
        if theme is not None:
            if theme in self.available_themes:
                self.theme = theme
            else:
                self.notify(
                    f"{self._core.config_file}: no theme has the name `{theme}`. Press ctrl+p and choose Theme to see the names.",
                    severity="error",
                    markup=False,
                )
        tree = self.query_one(Tree)
        tree.show_root = False
        tree.show_guides = False
        tree.guide_depth = 2
        tree.focus()
        try:
            project_name = self._core.project_name_at(Path.cwd())
        except PlankitError:  # the working folder is not in a Git repository, so it is no project
            project_name = None
        if project_name in self._core.project_names():
            self._load(project_name, self._start_task)
        else:
            self.action_pick_project()

    def action_pick_project(self) -> None:
        """Open the list of the store's projects, and show the tasks of the one the user chooses."""
        project_names = self._core.project_names()
        if not project_names:
            self.notify(f"{self._core.projects_dir} has no projects. Run `plankit init` in a project.", markup=False)
            return

        def on_result(project_name: str | None) -> None:
            if project_name is not None:
                self._load(project_name)

        self.push_screen(ProjectPicker(project_names, self._project_name), on_result)  # type: ignore[unused-awaitable]  # Textual opens the screen without an await; nothing here waits for it

    def action_reload(self) -> None:
        """List the tasks of the project on the screen again from disk."""
        if self._project_name is not None:
            self._load(self._project_name)

    def _load(self, project_name: str, cursor_number: int | None = None) -> None:
        """List the tasks of the project from disk, and make it the project on the screen.

        For the project that is on the screen already, the cursor stays on the task or the status it was on. With
        *cursor_number*, the cursor goes to the task with that number, and its status is opened when it is folded; a
        number that no task of the project has becomes a message. When the tasks cannot be listed, the screen stays as
        it was.
        """
        try:
            tasks = self._core.list_tasks(project_name)
        except PlankitError as e:
            self.notify(str(e), severity="error", markup=False)
            return
        # The first screen holds the list. `self.query_one` searches the screen on top, and that is a dialog when a
        # commit ends while one is open.
        tree = self.screen_stack[0].query_one(Tree)
        cursor_data = None
        if project_name != self._project_name:
            # Numbers are counted per project, so the cursor and the scroll of the text do not pass to another project.
            self._project_name = project_name
            self._shown = (None, False)
        elif tree.cursor_node is not None:
            cursor_data = tree.cursor_node.data
        if cursor_number is not None:
            cursor_task = next((task for task in tasks if task.number == cursor_number), None)
            if cursor_task is None:
                self.notify(f"Task {cursor_number} is not in the project {project_name}.", severity="warning", markup=False)
            else:
                cursor_data = cursor_task
                self._folded.discard(cursor_task.status)
        tree.border_title = Content(project_name)
        # Without a cursor, the move to a task below always tells the app to show that task, also when the line is the same.
        tree.unselect()
        tree.clear()
        number_width = max((len(str(task.number)) for task in tasks), default=1)
        line = 0  # the line of the list that the next node takes
        first_line = cursor_line = None
        for status, group in groupby(tasks, key=lambda task: task.status):
            tasks_of_status = list(group)
            is_open = status not in self._folded
            node = tree.root.add(Text.assemble(status, (f" {len(tasks_of_status)}", "dim")), data=status, expand=is_open)
            if cursor_data == status:
                cursor_line = line
            line += 1
            for task in tasks_of_status:
                # The title is a Text: Tree would read square brackets in a str as markup.
                label = Text.assemble(
                    "● " if task.changed else "  ",  # TaskTree colours the mark
                    (f"{task.number:>{number_width}} ", "dim"),
                    # A closed task shows how its work ended; `?` stands for a header that names no result.
                    ({"done": "✓ ", "dropped": "✗ ", None: "? "}[task.result], "dim") if status == "closed" else "",
                    task.title,
                )
                node.add_leaf(label, data=task)
                if not is_open:
                    continue  # a task in a folded group has no line
                if first_line is None:
                    first_line = line
                if isinstance(cursor_data, Task) and task.number == cursor_data.number:
                    cursor_line = line
                line += 1
        target_line = first_line if cursor_line is None else cursor_line
        if target_line is None:
            self._show_task(None)
        else:
            tree.move_cursor_to_line(target_line)

    def action_focus_list(self) -> None:
        """Move the keyboard from the text of a task back to the list of tasks."""
        self.query_one(Tree).focus()

    def on_tree_node_highlighted(self, event: Tree.NodeHighlighted[Task | str]) -> None:
        """Show the task under the cursor; a status under the cursor empties the pane."""
        self._show_task(event.node.data if isinstance(event.node.data, Task) else None)

    def on_tree_node_selected(self, event: Tree.NodeSelected[Task | str]) -> None:
        """Enter on a task reads it again and moves the keyboard to its text, where the arrow and page keys scroll it."""
        if isinstance(event.node.data, Task):
            self._show_task(event.node.data)
            self.query_one("#task").focus()

    def on_tree_node_expanded(self, event: Tree.NodeExpanded[Task | str]) -> None:
        """Remember that the user opened a status, so a reload keeps it open."""
        self._folded.discard(str(event.node.data))

    def on_tree_node_collapsed(self, event: Tree.NodeCollapsed[Task | str]) -> None:
        """Remember that the user folded a status, so a reload keeps it folded."""
        self._folded.add(str(event.node.data))

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:  # noqa: ARG002  # Textual sets the signature; the answer depends on the action alone
        """Hide and turn off a key where it has nothing to do.

        `e` without a task under the cursor, `m` on a task without a move in the menu, `C` on a task with nothing to
        commit, `d` on a task with nothing to compare, and the keys of the changes outside the diff view.
        """
        if action == "edit":
            return self._status is not None
        if action == "move":
            return self._status in MENU_MOVES
        if action == "commit":
            return self._has_changes
        if action == "toggle_diff":
            return self._has_diff
        if action == "scroll_to_change":
            return self._shown[1]
        return True

    def action_commit(self) -> None:
        """Commit the uncommitted changes of the task under the cursor to the store's history, with the message `saved`.

        The task is committed as it is on disk, in a thread: see `_run_job`.
        """
        node = self.query_one(Tree).cursor_node
        if node is None or not isinstance(node.data, Task):
            return
        number = node.data.number

        def commit(project_name: str) -> Notice:
            report = self._core.commit_tasks(project_name, [number], "saved")
            if report is None:  # the task was committed, or its change undone, after the TUI last showed it
                return f"Task {number} has no changes to commit", "information"
            return self._commit_notice(f"Task {number} committed", report)

        self._run_job(number, f"Committing task {number}…", f"Task {number} is not committed", commit, follow=False)

    def action_edit(self) -> None:
        """Open the file of the task under the cursor in the user's editor, then list the tasks again from disk.

        The editor is the command in `$VISUAL`, or else in `$EDITOR`, with its arguments, such as `code --wait`. The
        TUI gives the terminal to the editor until the command ends. With an editor that returns at once, such as `code`
        without `--wait`, the TUI shows the task as it was before the edit. While a change of the task runs, the key
        does nothing: a move would take the file away from the editor, and a save would then make a second file.
        """
        node = self.query_one(Tree).cursor_node
        if self._project_name is None or node is None or not isinstance(node.data, Task):
            return
        if self._job_runs(self._project_name, node.data.number):
            return
        try:
            editor = shlex.split(os.environ.get("VISUAL") or os.environ.get("EDITOR") or "")
        except ValueError as e:  # a quote without its pair
            self.notify(f"The editor command cannot be read: {e}", severity="error", markup=False)
            return
        if not editor:
            self.notify("Set $EDITOR to your editor's command, such as `vim` or `code --wait`.", severity="error", markup=False)
            return
        try:
            file = self._core.task_file(self._project_name, node.data.number)
        except PlankitError as e:
            self.notify(str(e), severity="error", markup=False)
            return
        try:
            with self.suspend():
                # The exit code is not checked: an editor quit without a save, such as `:cq` in Vim, is no error here.
                subprocess.run([*editor, str(file)], check=False)  # noqa: S603  # the command is the user's own editor
        except OSError as e:  # the editor's program is not found or cannot run
            self.notify(f"The editor did not start: {e}", severity="error", markup=False)
        self._load(self._project_name)

    def action_move(self) -> None:
        """Open the menu of moves for the task under the cursor, and make the move the user picks, with its commit.

        The menu offers the moves from the status the task had when it was shown. A move is refused when another
        session has moved the task since then: from its new status the move may start an agent's work. A pause first
        asks for its reason. The move runs in a thread: see `_run_job`.
        """
        node = self.query_one(Tree).cursor_node
        source = self._status
        if self._project_name is None or node is None or not isinstance(node.data, Task) or source not in MENU_MOVES:
            return
        number = node.data.number
        if self._job_runs(self._project_name, number):
            return

        def move(target: Status, reason: str | None, result: Result | None) -> None:
            def change(project_name: str) -> Notice:
                current = self._core.task_file(project_name, number).parent.name
                if current != source:
                    raise PlankitError(f"another session moved it to `{current}`. Press r to see it.")
                report = self._core.move_task(project_name, number, target, reason=reason, result=result)
                if report.changes_wait:
                    return f"Task {number} moved to {target}, without a commit: its changes wait for C", "information"
                return self._commit_notice(f"Task {number} moved to {target}", report.commit)

            self._run_job(number, f"Moving task {number} to {target}…", f"Task {number} is not moved", change, follow=True)

        def delete() -> None:
            def change(project_name: str) -> Notice:
                return self._commit_notice(f"Finding {number} deleted", self._core.delete_finding(project_name, number))

            self._run_job(number, f"Deleting finding {number}…", f"Finding {number} is not deleted", change, follow=False)

        def on_reason(reason: str | None) -> None:
            if reason is not None:
                move("paused", reason, None)

        def on_pick(picked: MenuMove | None) -> None:
            if picked is None:
                return
            if picked.status is None:
                delete()
            elif picked.status == "paused":
                self.push_screen(PauseReason(number), on_reason)  # type: ignore[unused-awaitable]  # Textual opens the screen without an await; nothing here waits for it
            else:
                move(picked.status, None, picked.result)

        self.push_screen(MoveMenu(number, MENU_MOVES[source]), on_pick)  # type: ignore[unused-awaitable]  # Textual opens the screen without an await; nothing here waits for it

    def _job_runs(self, project_name: str, number: int) -> bool:
        """Return whether a change of the numbered task of the project runs now."""
        return any(job.project_name == project_name and job.number == number for job in self._jobs.values())

    def _run_job(self, number: int, running: str, failed: str, change: Callable[[str], Notice], *, follow: bool) -> None:
        """Run *change* of the numbered task of the project on the screen in a thread; `on_worker_state_changed` shows its notice.

        *change* takes the project's name. A commit also pushes, and a remote may answer late, so the TUI takes keys
        meanwhile and says *running*. A `PlankitError` of *change* becomes the notice *failed* with the error. While a
        change of a task runs, a new change of that task is dropped, and a change of another task waits for its end.
        """
        project_name = self._project_name
        if project_name is None or self._job_runs(project_name, number):
            return
        self.notify(running, markup=False)

        def run() -> Notice:
            # One change at a time: two at once may fail on the lock of the store's index, and the remote refuses the
            # push of one of them.
            with self._store_lock:
                try:
                    return change(project_name)
                except PlankitError as e:
                    return f"{failed}: {e}", "error"

        # `exit_on_error=False`: by default an error raised in a worker closes the TUI.
        self._jobs[self.run_worker(run, thread=True, exit_on_error=False)] = StoreJob(project_name, number, follow)

    @staticmethod
    def _commit_notice(done: str, report: CommitReport | None) -> Notice:
        """Return *done* as the notice of a change that made *report*, or a warning when its push failed: the commit is made."""
        if report is not None and report.push_error is not None:
            return f"{done}, but the push failed: {report.push_error}", "warning"
        return done, "information"

    def on_worker_state_changed(self, event: Worker.StateChanged) -> None:
        """Show the notice of a change that `_run_job` started, then list the tasks again, so the list shows the change.

        The tasks are listed again only while the project of the change is still on the screen. The cursor follows a
        moved task to its new status only while it is still on that task: a push may end the move seconds later, when
        the user has gone on to another task.
        """
        if event.state not in {WorkerState.SUCCESS, WorkerState.ERROR} or event.worker not in self._jobs:
            return
        job = self._jobs.pop(event.worker)
        if event.worker.error is not None:
            raise event.worker.error
        message, severity = event.worker.result  # type: ignore[misc]  # after a success the worker holds the Notice that `run` returned, never None
        self.notify(message, severity=severity, markup=False)
        if job.project_name == self._project_name:
            # The first screen holds the list; a dialog may be open on top of it.
            node = self.screen_stack[0].query_one(Tree).cursor_node
            on_task = node is not None and isinstance(node.data, Task) and node.data.number == job.number
            self._load(job.project_name, job.number if job.follow and on_task else None)

    def action_toggle_diff(self) -> None:
        """Switch the right pane between the text of a task and its diff, for the task under the cursor and the tasks after it."""
        self._diff_view = not self._diff_view
        node = self.query_one(Tree).cursor_node
        self._show_task(node.data if node is not None and isinstance(node.data, Task) else None)

    def action_scroll_to_change(self, direction: int) -> None:
        """Scroll the diff to the nearest change that starts below the top of the pane, or above it when *direction* is -1.

        A change is the lines removed and added in one place.
        """
        pane = self.query_one("#task")
        diff_top = self.query_one("#diff").virtual_region.y
        # The row of a change comes from the layout, not from the number of its line: a long line takes several rows.
        tops = [diff_top + block.virtual_region.y for block in self.query("#diff > .change")]
        if direction > 0:
            target = next((top for top in tops if top > pane.scroll_y), None)
        else:
            target = next((top for top in reversed(tops) if top < pane.scroll_y), None)
        if target is not None:
            pane.scroll_to(y=target, animate=False)

    def _show_task(self, task: Task | None) -> None:
        """Read the task from disk and show it in the right pane; None empties the pane.

        The pane shows the task's header and its Markdown. In the diff view, a task that has a diff is shown as the
        source of its whole file: a removed line with `-`, an added line with `+`, each in its colour. The task is found
        by its number, so a task that another session moved to another status is still shown.
        """
        title, header, body, diff = None, "", "", None
        self._has_changes = False
        self._status = None
        if task is not None and self._project_name is not None:
            try:
                content = self._core.read_task(self._project_name, task.number)
            except PlankitError as e:
                self.notify(str(e), severity="error", markup=False)
            else:
                title = Content(f"{content.file.parent.name}/{content.file.name}")
                header = " · ".join(content.header.splitlines())
                body = content.body
                diff = content.diff
                self._has_changes = content.changed
                self._status = content.file.parent.name
        self._has_diff = diff is not None
        shows_diff = self._diff_view and diff is not None
        # The first screen holds the pane. `self.query_one` searches the screen on top, and that is a dialog when a
        # commit ends while one is open.
        screen = self.screen_stack[0]
        pane = screen.query_one("#task")
        pane.border_title = title
        header_line = screen.query_one("#header", Static)
        header_line.update(header)
        header_line.display = bool(header) and not shows_diff
        markdown = screen.query_one(Markdown)
        markdown.update("" if shows_diff else body)  # type: ignore[unused-awaitable]  # Textual updates the text without an await; nothing here waits for it
        markdown.display = not shows_diff
        diff_box = screen.query_one("#diff")
        diff_box.remove_children()  # type: ignore[unused-awaitable]  # Textual removes the lines without an await; nothing here waits for it
        diff_box.display = shows_diff
        if shows_diff and diff is not None:
            blocks = []
            previous_kind = "same"
            # One widget for each run of lines of one kind: its background then fills the width of the pane, and the
            # layout knows the row where a change starts.
            for kind, lines in groupby(diff, key=lambda line: line.kind):
                # A grid keeps the mark in its own column, so the rest of a long line wraps under the text, not under the mark.
                grid = Table.grid(expand=True)
                grid.add_column(width=2)
                # `fold`: by default Rich cuts a word that is longer than the column, such as a URL, and puts `…` for its end.
                grid.add_column(ratio=1, overflow="fold")
                mark = {"same": " ", "removed": "-", "added": "+"}[kind]
                for line in lines:
                    grid.add_row(mark, Text(line.text))
                # `change` marks the first block of a change: the added lines of a rewrite follow its removed lines.
                blocks.append(Static(grid, classes=f"{kind} change" if kind != "same" and previous_kind == "same" else kind))
                previous_kind = kind
            diff_box.mount(*blocks)  # type: ignore[unused-awaitable]  # Textual adds the lines without an await; nothing here waits for it
        self.refresh_bindings()  # Textual asks `check_action` again only now: a move of the cursor changes no focus
        shown = (task.number if task is not None else None, shows_diff)
        if shown != self._shown:
            self._shown = shown
            pane.scroll_home(animate=False)
