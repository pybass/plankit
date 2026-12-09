"""TUI client: a terminal screen that shows the tasks of the store's projects and commits their changes."""

from itertools import groupby
from pathlib import Path
from threading import Lock
from typing import ClassVar

from rich.style import Style
from rich.table import Table
from rich.text import Text
from textual.app import App, ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.content import Content
from textual.screen import ModalScreen
from textual.widgets import Footer, Markdown, OptionList, Static, Tree
from textual.widgets.tree import TreeNode
from textual.worker import Worker, WorkerState

from plankit.core.core import Core
from plankit.core.errors import PlankitError
from plankit.core.models import CommitReport, Task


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
    commits the uncommitted changes of the task under the cursor: the only change that the TUI makes in the store.
    """

    TITLE = "plankit"  # the title of the terminal window or tab

    # The keys that `check_action` hides come last, and the keys before them then keep their places. `C` stands before
    # the keys of the diff: a task that has a diff has something to commit too.
    # The two keys of the changes share a group, so the line of keys shows them as one entry, `[ ] Change`.
    # Each key has a second one: the letter on the same key of the Russian layout, where the terminal sends that letter.
    # The line of keys shows only the first key of an action.
    BINDINGS: ClassVar[list[BindingType]] = [
        ("p,з", "pick_project", "Project"),
        ("r,к", "reload", "Reload"),
        ("q,й", "quit", "Quit"),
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
        self._folded = {"paused", "done", "cancelled"}
        self._diff_view = False  # the user turned the diff view on; it holds from task to task
        self._has_diff = False  # the task in the right pane has something to compare
        self._has_changes = False  # the task in the right pane has uncommitted changes
        # The commits that run now: the worker of each, with its project and the number of its task.
        self._commits: dict[Worker[CommitReport | None], tuple[str, int]] = {}
        self._commit_lock = Lock()  # held by the commit that works in the store; the others of `_commits` wait for it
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

        `C` on a task with nothing to commit, `d` on a task with nothing to compare, and the keys of the changes outside
        the diff view.
        """
        if action == "commit":
            return self._has_changes
        if action == "toggle_diff":
            return self._has_diff
        if action == "scroll_to_change":
            return self._shown[1]
        return True

    def action_commit(self) -> None:
        """Commit the uncommitted changes of the task under the cursor to the store's history, with the message `saved`.

        The task is committed as it is on disk. The commit also pushes, and a remote may answer late, so it runs in a
        thread: the TUI takes keys meanwhile, and `on_worker_state_changed` shows the result. While the commit of a task
        runs, the key does nothing on that task, and the commit of another task waits for its end.
        """
        node = self.query_one(Tree).cursor_node
        if self._project_name is None or node is None or not isinstance(node.data, Task):
            return
        project_name, number = self._project_name, node.data.number
        if (project_name, number) in self._commits.values():
            return
        self.notify(f"Committing task {number}…", markup=False)

        def commit() -> CommitReport | None:
            # One commit at a time: two at once may fail on the lock of the store's index, and the remote refuses the
            # push of one of them.
            with self._commit_lock:
                return self._core.commit_tasks(project_name, [number], "saved")

        # `exit_on_error=False`: by default an error raised in a worker closes the TUI, and a commit may fail.
        self._commits[self.run_worker(commit, thread=True, exit_on_error=False)] = (project_name, number)

    def on_worker_state_changed(self, event: Worker.StateChanged) -> None:
        """Say how a commit that `action_commit` started has ended, then list the tasks again, so the mark of the task goes.

        A failed push is a warning, since the commit is made. A commit that failed is an error message. The tasks are
        listed again only while the project of the commit is still on the screen.
        """
        if event.state not in {WorkerState.SUCCESS, WorkerState.ERROR} or event.worker not in self._commits:
            return
        project_name, number = self._commits.pop(event.worker)
        error = event.worker.error
        report: CommitReport | None = event.worker.result
        if isinstance(error, PlankitError):
            self.notify(f"Task {number} is not committed: {error}", severity="error", markup=False)
        elif error is not None:
            raise error
        elif report is None:  # the task was committed, or its change undone, after the TUI last showed it
            self.notify(f"Task {number} has no changes to commit", markup=False)
        elif report.push_error is not None:
            self.notify(f"Task {number} committed, but the push failed: {report.push_error}", severity="warning", markup=False)
        else:
            self.notify(f"Task {number} committed", markup=False)
        if project_name == self._project_name:
            self._load(project_name)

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
