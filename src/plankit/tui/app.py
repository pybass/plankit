"""TUI client: a terminal screen that shows the tasks, procedures, rejected ideas, and rules of a project, and changes them."""

import os
import shlex
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from itertools import groupby
from pathlib import Path
from threading import Lock
from typing import ClassVar

from rich.segment import Segment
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
from textual.strip import Strip
from textual.widget import Widget
from textual.widgets import Footer, Input, Markdown, OptionList, Static, Tree
from textual.widgets.tree import TreeNode
from textual.worker import Worker, WorkerState

from plankit.core.core import Core
from plankit.core.errors import PlankitError
from plankit.core.models import CommitReport, Entries, EntryList, MoveTarget, Procedure, RecordContent, Task

type Notice = tuple[str, SeverityLevel]  # a message for the screen, with its severity
type Record = Task | Procedure | EntryList  # a line of the list that shows a file on the right
# A record as the TUI knows it: its kind and its number. A task and a procedure may have the same number.
type RecordKey = tuple[str, int]

# The names on the screen of the records that are one file with numbered entries.
ENTRIES_NAMES: dict[Entries, str] = {"rejected": "Rejected ideas", "rules": "Rules"}


def record_key(record: Record) -> RecordKey:
    """Return the kind and the number of a record; the rejected ideas are one file, with the number 0, and so are the rules."""
    if isinstance(record, Task):
        return "task", record.number
    if isinstance(record, Procedure):
        return "procedure", record.number
    return record.entries, 0


@dataclass(frozen=True, slots=True)
class MenuMove:
    """One item of the menu of moves: the letter that picks it, its text, and where it moves the task."""

    key: str
    label: str
    target: MoveTarget | None  # None = delete the finding or the task


# The moves that the menu offers from each status: only the moves that are the user's word and need no edit of the
# task's text after them. Inside one status each letter picks one item.
MENU_MOVES: dict[str, tuple[MenuMove, ...]] = {
    "inbox": (MenuMove("n", "to new: accept the finding", "new"), MenuMove("d", "delete the finding", None)),
    "new": (MenuMove("p", "to paused", "paused"), MenuMove("d", "delete the task", None)),
    "planning": (
        MenuMove("a", "to approved", "approved"),
        MenuMove("p", "to paused", "paused"),
        MenuMove("d", "delete the task", None),
    ),
    "doing": (MenuMove("d", "to closed, as done", "done"),),
    "paused": (MenuMove("p", "to planning", "planning"), MenuMove("d", "delete the task", None)),
}


@dataclass(frozen=True, slots=True)
class StoreJob:
    """A change of the store that runs in a thread of the TUI: a commit, a move, or a deletion."""

    project_name: str
    key: RecordKey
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


class ReasonInput(ModalScreen[str | None]):
    """A dialog that asks why a task is paused or deleted; gives the line, which may be empty, or None when Escape closes it."""

    BINDINGS: ClassVar[list[BindingType]] = [("escape", "cancel", "Cancel")]

    DEFAULT_CSS = """
    ReasonInput {
        align: center middle;
    }
    ReasonInput Input {
        width: 70;
        border: round $primary;
    }
    """

    def __init__(self, title: str, placeholder: str) -> None:
        super().__init__()
        self._title = title
        self._placeholder = placeholder

    def compose(self) -> ComposeResult:
        """Render one line for the reason."""
        reason = Input(placeholder=self._placeholder)
        reason.border_title = self._title
        yield reason

    def on_input_submitted(self, event: Input.Submitted) -> None:
        """Enter gives the reason."""
        self.dismiss(event.value)  # type: ignore[unused-awaitable]  # Textual forbids an await of dismiss in the screen's own handler

    def action_cancel(self) -> None:
        """Close the dialog, and the task stays as it is."""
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


class RecordTree(Tree[Record | str]):
    """The list of records, where a node holds a record, the name of a group (`Procedures` or a status), or None for the gap.

    The gap is the empty line above the tasks; the cursor passes over it. Each line fills the width of the list: an icon
    and a count for a group and for the rejected ideas and the rules, a cut title for a task and a procedure. The colours
    come from the theme: one for what waits for the user's word, one for the statuses of open tasks.
    """

    # Plain Unicode, so that no special font is needed. The circle fills as a task goes from `new` to `doing`.
    ICONS: ClassVar[dict[str, str]] = {
        "rules": "§",
        "Procedures": "≡",
        "rejected": "⊘",
        "doing": "●",
        "approved": "◕",
        "planning": "◔",
        "new": "○",
        "inbox": "↓",
        "paused": "‖",
        "closed": "✓",
    }

    COMPONENT_CLASSES: ClassVar[set[str]] = {"record-tree--waiting", "record-tree--open"}

    DEFAULT_CSS = """
    RecordTree > .record-tree--waiting {
        color: $text-warning;
    }
    RecordTree > .record-tree--open {
        color: $text-primary;
    }
    /* In an ANSI theme, Textual draws no cursor in a list without the focus. */
    RecordTree:ansi:blur > .tree--cursor {
        color: $primary;
        background: ansi_default;
        text-style: underline;
    }
    /* The blue of many dark terminals is too dark for text on their background. */
    RecordTree:ansi:dark > .record-tree--open, RecordTree:ansi:dark:blur > .tree--cursor {
        color: ansi_bright_blue;
    }
    /* `ansi-light` takes its colours from the terminal, and the white that Textual gives the cursor's text may be a grey
       there. The reverse of blue text has the terminal's background as its text. */
    RecordTree:ansi:light:focus > .tree--cursor {
        color: $primary;
        background: ansi_default;
        text-style: reverse;
    }
    """

    def validate_cursor_line(self, value: int) -> int:
        """Keep the cursor inside the list, and move it past the gap in the direction it goes."""
        line = super().validate_cursor_line(value)
        node = self.get_node_at_line(line)
        if node is not None and node.data is None:
            return line + 1 if line > self.cursor_line else line - 1
        return line

    def get_label_width(self, node: TreeNode[Record | str]) -> int:  # noqa: ARG002  # Textual sets the signature; no label is wider than the list
        """Return 0: `render_label` fits each label to the list, so the list never scrolls sideways."""
        return 0

    def render_line(self, y: int) -> Strip:
        """Draw the gap as an empty line that takes no click, and the cursor over the indent of a record too."""
        line = y + self.scroll_offset.y
        node = self.get_node_at_line(line)
        if node is not None and node.data is None:
            return Strip.blank(self.size.width, self.rich_style)
        strip = super().render_line(y)
        if line == self.cursor_line and node is not None and node.parent is not self.root:
            style = self.get_component_rich_style("tree--cursor") + Style(meta={"line": line})
            return Strip([Segment("  ", style), *strip.crop(2)])
        return strip

    def render_label(self, node: TreeNode[Record | str], base_style: Style, style: Style) -> Text:  # noqa: ARG002  # Textual sets the signature; the label has no part in the base style
        """Lay out one line of the list; the line of the cursor has one colour."""
        data = node.data
        on_cursor = node is self.cursor_node
        dim = Style() if on_cursor else Style(dim=True)
        waiting_style, open_style = (
            Style() if on_cursor else self.get_component_rich_style(f"record-tree--{name}", partial=True)
            for name in ("waiting", "open")
        )
        title = Text.assemble(node.label)
        if on_cursor:
            title = Text(title.plain)
        if isinstance(data, Task | Procedure):
            left = Text("* " if data.changed else "  ", waiting_style)
            right = Text("  ")
            width = self.size.width - 2  # the indent
        else:
            key = data.entries if isinstance(data, EntryList) else str(data)
            count = data.count if isinstance(data, EntryList) else len(node.children)
            if node.allow_expand:
                # The `toggle` in the meta makes a click on the arrow fold the group.
                left = Text.assemble(("▾ " if node.is_expanded else "▸ ", dim + Style.from_meta({"toggle": True})))
            else:
                left = Text.assemble(("* " if isinstance(data, EntryList) and data.changed else "  ", waiting_style))
            tone = waiting_style if key == "inbox" else open_style if key in {"doing", "approved", "planning", "new"} else None
            left.append(f"{self.ICONS[key]} ", dim if tone is None else tone)
            title.stylize(tone if tone is not None else dim if count == 0 else Style())
            right = Text(f" {count}  ", dim)
            width = self.size.width
        title.truncate(max(1, width - left.cell_len - right.cell_len), overflow="ellipsis", pad=True)
        label = Text.assemble(left, title, right)
        label.stylize_before(style)
        return label


class PlankitApp(App[None]):
    """A project's rules, procedures, rejected ideas, and tasks on the left; the selected one's text or diff on the right.

    It opens with the project of the working folder, or with the list of projects when that folder is no project of
    the store. With *task*, the cursor starts on the task of that project with this number. Every reading goes to the
    disk, so a change made by another session shows without a restart. The diff view shows the source of the whole
    file with its uncommitted changes marked. A record with nothing to compare always shows its text. One key
    commits the uncommitted changes of the record under the cursor, another opens its file in the user's editor, and
    another opens the menu of moves of a task. The focus mode leaves only the text or the diff of the record on the
    screen.
    """

    TITLE = "plankit"  # the title of the terminal window or tab

    # The keys that `check_action` hides come last, and the keys before them then keep their places. `f` comes first of
    # them: every record has it. `e` comes next: every record with a file has it. Then `m`: most tasks have a move. `C`
    # stands before the keys of the diff: a record that has a diff has something to commit too.
    # The two keys of the changes share a group, so the line of keys shows them as one entry, `[ ] Change`.
    # Each key has a second one: the letter on the same key of the Russian layout, where the terminal sends that letter.
    # The line of keys shows only the first key of an action.
    BINDINGS: ClassVar[list[BindingType]] = [
        ("p,з", "pick_project", "Project"),
        ("r,к", "reload", "Reload"),
        ("q,й", "quit", "Quit"),
        ("f,а", "toggle_focus_mode", "Focus"),  # noqa: RUF001  # the second key is the Cyrillic letter on purpose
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
        Binding("escape", "back_to_list", "Back to the list", show=False),
    ]

    CSS = """
    #tasks {
        width: 35%;
        min-width: 30;
        max-width: 70;
        border: round $foreground 20%;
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
    #header.hidden, .focus-mode #header, .focus-mode #tasks, .focus-mode Footer {
        display: none;
    }
    .focus-mode #task, .focus-mode #task:focus {
        border: none;
        align-horizontal: center;
    }
    /* Textual draws this heading as wide as its text, so a long one would lose its end instead of wrapping. */
    MarkdownH3 {
        max-width: 100%;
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
        # The groups folded away in the list: `Procedures` or a status. Not `_closed`: Textual keeps its own state under
        # that name.
        self._folded = {"Procedures", "paused", "closed"}
        self._focus_mode = False  # only the text or the diff of the record is on the screen
        self._diff_view = False  # the user turned the diff view on; it holds from record to record
        self._has_text = False  # the right pane shows a text or a diff, not an empty record or a group
        self._has_diff = False  # the record in the right pane has something to compare
        self._has_changes = False  # the record in the right pane has uncommitted changes
        self._editable = False  # the record in the right pane has a file; the rejected ideas and the rules may have none
        self._status: str | None = None  # the status of the task in the right pane, as its folder was when it was read
        self._jobs: dict[Worker[Notice], StoreJob] = {}  # the changes of the store that run now, by their workers
        self._store_lock = Lock()  # held by the job that works in the store; the others of `_jobs` wait for it
        # The record in the right pane, and whether the pane shows its diff; a change of either resets the pane's scroll.
        self._shown: tuple[RecordKey | None, bool] = (None, False)

    def compose(self) -> ComposeResult:
        """Render the list of records, the pane with one record as its text or as its diff, and the line of keys."""
        with Horizontal():
            yield RecordTree("", id="tasks")
            with VerticalScroll(id="task"):
                yield Static(id="header", markup=False)
                yield Markdown()
                yield Vertical(id="diff")
        yield Footer()

    def on_mount(self) -> None:
        """Apply the settings, then show the project of the working folder, with the cursor on the start task.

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
        text_width = self._core.config.tui.text_width
        if isinstance(text_width, int):
            # A CSS width counts the padding, 2 columns on each side. The diff has none, but its column of marks takes 2.
            self.query_one("#header").styles.max_width = text_width + 4
            self.query_one(Markdown).styles.max_width = text_width + 4
            self.query_one("#diff").styles.max_width = text_width + 2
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
        """Open the list of the store's projects, and show the records of the one the user chooses."""
        project_names = self._core.project_names()
        if not project_names:
            self.notify(f"{self._core.projects_dir} has no projects. Run `plankit init` in a project.", markup=False)
            return

        def on_result(project_name: str | None) -> None:
            if project_name is not None:
                self._load(project_name)

        self.push_screen(ProjectPicker(project_names, self._project_name), on_result)  # type: ignore[unused-awaitable]  # Textual opens the screen without an await; nothing here waits for it

    def action_reload(self) -> None:
        """List the records of the project on the screen again from disk."""
        if self._project_name is not None:
            self._load(self._project_name)

    def _load(self, project_name: str, cursor_number: int | None = None) -> None:  # noqa: PLR0915  # one list of all kinds of records; the line of each is counted for the cursor
        """List all records of the project from disk, and make it the project on the screen.

        For the project that is on the screen already, the cursor stays on the record or the group it was on. With
        *cursor_number*, the cursor goes to the task with that number, and its status is opened when it is folded; a
        number that no task of the project has becomes a message, which says so when the task was deleted. Otherwise
        the cursor starts on the first task. When the records cannot be listed, the screen stays as it was.
        """
        try:
            procedures = self._core.list_procedures(project_name)
            rejected = self._core.entry_list(project_name, "rejected")
            rules = self._core.entry_list(project_name, "rules")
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
                # `task_file` says why the number has no task: it was deleted, or the project never had it.
                try:
                    self._core.task_file(project_name, cursor_number)
                except PlankitError as e:
                    self.notify(str(e), severity="warning", markup=False)
            else:
                cursor_data = cursor_task
                self._folded.discard(cursor_task.status)
        cursor = cursor_data if cursor_data is None or isinstance(cursor_data, str) else record_key(cursor_data)
        tree.border_title = Content(project_name)
        # Without a cursor, the move to a task below always tells the app to show that task, also when the line is the same.
        tree.unselect()
        tree.clear()
        line = 0  # the line of the list that the next node takes
        first_line = cursor_line = None

        def add_group(name: str, *, has_children: bool) -> TreeNode[Record | str]:
            """Add the line of a group; an empty group is a leaf, so it has no arrow."""
            nonlocal line, cursor_line
            if cursor == name:
                cursor_line = line
            line += 1
            label = Text(name.capitalize())
            if has_children:
                return tree.root.add(label, data=name, expand=name not in self._folded)
            return tree.root.add_leaf(label, data=name)

        def add_record(parent: TreeNode[Record | str], label: Text, record: Record, *, shown: bool) -> None:
            """Add the line of a record; *shown* = its group is open, so the record takes a line of the list."""
            nonlocal line, cursor_line
            parent.add_leaf(label, data=record)
            if shown:
                if cursor == record_key(record):
                    cursor_line = line
                line += 1

        # RecordTree adds the icons, the counts, the marks of a change, and the colours of the groups.
        add_record(tree.root, Text(ENTRIES_NAMES["rules"]), rules, shown=True)
        node = add_group("Procedures", has_children=bool(procedures))
        number_width = max((len(str(procedure.number)) for procedure in procedures), default=1)
        for procedure in procedures:
            # The title is a Text: Tree would read square brackets in a str as markup.
            label = Text.assemble((f"{procedure.number:>{number_width}} ", "dim"), procedure.title.replace("`", ""))
            add_record(node, label, procedure, shown="Procedures" not in self._folded)
        add_record(tree.root, Text(ENTRIES_NAMES["rejected"]), rejected, shown=True)
        if tasks:
            tree.root.add_leaf("", data=None)  # the gap
            line += 1
        number_width = max((len(str(task.number)) for task in tasks), default=1)
        for status, group in groupby(tasks, key=lambda task: task.status):
            is_open = status not in self._folded
            node = add_group(status, has_children=True)
            for task in group:
                label = Text.assemble(
                    (f"{task.number:>{number_width}} ", "dim"),
                    # A closed task shows how its work ended; `?` stands for a header that names no result.
                    ({"done": "✓ ", "dropped": "✗ ", None: "? "}[task.result], "dim") if status == "closed" else "",
                    task.title.replace("`", ""),
                )
                if is_open and first_line is None:
                    first_line = line
                add_record(node, label, task, shown=is_open)
        target_line = cursor_line if cursor_line is not None else first_line if first_line is not None else 0
        tree.move_cursor_to_line(target_line)

    def action_back_to_list(self) -> None:
        """Leave the focus mode, or move the keyboard from the text of a record back to the list."""
        if self._focus_mode:
            self.action_toggle_focus_mode()
        else:
            self.query_one(Tree).focus()

    def action_toggle_focus_mode(self) -> None:
        """Turn the focus mode on or off for the record under the cursor, and keep the place in its text or diff."""
        pane = self.query_one("#task")
        box = self.query_one("#diff" if self._shown[1] else "Markdown")
        # The mode changes the width of the text, so the same words get another row. The place is therefore the block at
        # the top of the pane, and the part of that block which is above the pane.
        block = next((block for block in reversed(box.children) if self._top_row(block) <= pane.scroll_y), None)
        part = 0.0
        if block is not None and block.virtual_region.height:
            part = min(1, (pane.scroll_y - self._top_row(block)) / block.virtual_region.height)
        self._set_focus_mode(on=not self._focus_mode)

        def restore_place() -> None:
            row = pane.scroll_y
            if block is not None and block.is_attached:  # a reload may have replaced the blocks
                row = self._top_row(block) + round(part * block.virtual_region.height)
            # Also for the same row: a larger pane lowers the last row, and Textual would keep an old target below it.
            pane.scroll_to(y=row, animate=False)

        self.call_after_refresh(restore_place)

    @staticmethod
    def _top_row(block: Widget) -> int:
        """Return the row of the right pane where a block of the text or of the diff starts."""
        return block.virtual_region.y + (block.parent.virtual_region.y if isinstance(block.parent, Widget) else 0)

    def _set_focus_mode(self, *, on: bool) -> None:
        """Leave only the record on the screen, with the keyboard in it, or bring the list back, with the keyboard in the list."""
        self._focus_mode = on
        # The first screen holds the list and the pane; a dialog may be open on top of it when a move or a deletion ends.
        screen = self.screen_stack[0]
        # Textual's palette can maximize the list or the pane, and nothing else is then on the screen, and it can open a
        # panel of keys beside the text.
        screen.maximized = None
        if on:
            screen.query("HelpPanel").remove()  # type: ignore[unused-awaitable]  # Textual removes the panel without an await; nothing here waits for it
        screen.set_class(on, "focus-mode")
        screen.query_one("#task" if on else "#tasks").focus()

    def on_tree_node_highlighted(self, event: Tree.NodeHighlighted[Record | str]) -> None:
        """Show the record under the cursor; a group under the cursor empties the pane."""
        self._show(None if isinstance(event.node.data, str) else event.node.data)

    def on_tree_node_selected(self, event: Tree.NodeSelected[Record | str]) -> None:
        """Enter on a record reads it again and moves the keyboard to its text, where the arrow and page keys scroll it."""
        if event.node.data is not None and not isinstance(event.node.data, str):
            self._show(event.node.data)
            self.query_one("#task").focus()

    def on_tree_node_expanded(self, event: Tree.NodeExpanded[Record | str]) -> None:
        """Remember that the user opened a group, so a reload keeps it open."""
        self._folded.discard(str(event.node.data))

    def on_tree_node_collapsed(self, event: Tree.NodeCollapsed[Record | str]) -> None:
        """Remember that the user folded a group, so a reload keeps it folded."""
        self._folded.add(str(event.node.data))

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:  # noqa: ARG002  # Textual sets the signature; the answer depends on the action alone
        """Hide and turn off a key where it has nothing to do.

        `f` with no text in the pane, `e` without a file under the cursor, `m` on a record without a move in the menu, `C`
        on a record with nothing to commit, `d` on a record with nothing to compare, and the keys of the changes outside
        the diff view.
        """
        if action == "toggle_focus_mode":
            return self._has_text
        if action == "edit":
            return self._editable
        if action == "move":
            return self._status in MENU_MOVES
        if action == "commit":
            return self._has_changes
        if action == "toggle_diff":
            return self._has_diff
        if action == "scroll_to_change":
            return self._shown[1]
        return True

    def _cursor_record(self) -> Record | None:
        """Return the record under the cursor of the list; None on a group or on an empty list."""
        node = self.query_one(RecordTree).cursor_node
        if node is None or node.data is None or isinstance(node.data, str):
            return None
        return node.data

    def action_commit(self) -> None:
        """Commit the uncommitted changes of the record under the cursor to the store's history, with the message `saved`.

        The record is committed as it is on disk, in a thread: see `_run_job`.
        """
        record = self._cursor_record()
        if record is None:
            return
        name = (
            f"Task {record.number}"
            if isinstance(record, Task)
            else f"Procedure {record.number}"
            if isinstance(record, Procedure)
            else ENTRIES_NAMES[record.entries]
        )
        has, is_ = ("have", "are") if isinstance(record, EntryList) else ("has", "is")

        def commit(project_name: str) -> Notice:
            if isinstance(record, Task):
                report = self._core.commit(project_name, "saved", tasks=[record.number])
            elif isinstance(record, Procedure):
                report = self._core.commit(project_name, "saved", procedures=[record.number])
            else:
                report = self._core.commit(project_name, "saved", entries=[record.entries])
            if report is None:  # the record was committed, or its change undone, after the TUI last showed it
                return f"{name} {has} no changes to commit", "information"
            return self._commit_notice(f"{name} committed", report)

        self._run_job(record_key(record), f"Committing {name.lower()}…", f"{name} {is_} not committed", commit, follow=False)

    def action_edit(self) -> None:
        """Open the file of the record under the cursor in the user's editor, then list the records again from disk.

        The editor is the command in `$VISUAL`, or else in `$EDITOR`, with its arguments, such as `code --wait`. The
        TUI gives the terminal to the editor until the command ends. With an editor that returns at once, such as `code`
        without `--wait`, the TUI shows the record as it was before the edit. While a change of the record runs, the key
        does nothing: a move would take the file away from the editor, and a save would then make a second file. A
        missing file of rejected ideas or of rules is not opened: an agent creates it in the form that it must have.
        """
        record = self._cursor_record()
        if self._project_name is None or record is None or not self._editable:
            return
        if self._job_runs(self._project_name, record_key(record)):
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
            if isinstance(record, Task):
                file = self._core.task_file(self._project_name, record.number)
            elif isinstance(record, Procedure):
                file = self._core.procedure_file(self._project_name, record.number)
            else:
                file = self._core.entries_file(self._project_name, record.entries)
        except PlankitError as e:
            self.notify(str(e), severity="error", markup=False)
            return
        if not file.exists():  # another session deleted the rejected ideas or the rules after the TUI showed them
            self.notify(f"{file} is missing now. Press r to see it.", severity="error", markup=False)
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
        session has moved the task since then: from its new status the move may start an agent's work, and a finding
        that became a task would be deleted without a question. A pause and the deletion of a task first ask for the
        reason; a finding is deleted at once. The move runs in a thread: see `_run_job`.
        """
        node = self.query_one(Tree).cursor_node
        source = self._status
        if self._project_name is None or node is None or not isinstance(node.data, Task) or source not in MENU_MOVES:
            return
        number = node.data.number
        if self._job_runs(self._project_name, ("task", number)):
            return

        def move(target: MoveTarget, reason: str | None) -> None:
            def change(project_name: str) -> Notice:
                current = self._core.task_file(project_name, number).parent.name
                if current != source:
                    raise PlankitError(f"another session moved it to `{current}`. Press r to see it.")
                report = self._core.move_task(project_name, number, target, reason=reason)
                if report.changes_wait:
                    return f"Task {number} moved to {target}, without a commit: its changes wait for C", "information"
                return self._commit_notice(f"Task {number} moved to {target}", report.commit)

            key = ("task", number)
            self._run_job(key, f"Moving task {number} to {target}…", f"Task {number} is not moved", change, follow=True)

        def delete(reason: str | None) -> None:
            name = "Finding" if source == "inbox" else "Task"

            def change(project_name: str) -> Notice:
                current = self._core.task_file(project_name, number).parent.name
                if current != source:
                    raise PlankitError(f"another session moved it to `{current}`. Press r to see it.")
                report = self._core.delete_task(project_name, number, reason=reason)
                done = f"{name} {number} deleted"
                if report.refs_removed:
                    done += f", and removed from the refs of {', '.join(map(str, report.refs_removed))}"
                if report.refs_wait:
                    done += f"; the changes of {', '.join(map(str, report.refs_wait))} wait for C"
                return self._commit_notice(done, report.commit)

            key = ("task", number)
            self._run_job(key, f"Deleting {name.lower()} {number}…", f"{name} {number} is not deleted", change, follow=False)

        def on_pause_reason(reason: str | None) -> None:
            if reason is not None:
                move("paused", reason)

        def on_delete_reason(reason: str | None) -> None:
            if reason is not None:
                delete(reason)

        def on_pick(picked: MenuMove | None) -> None:
            if picked is None:
                return
            if picked.target is None:
                if source == "inbox":
                    delete(None)
                else:
                    dialog = ReasonInput(f"Delete task {number}", "Why? It may stay empty. Enter deletes the task.")
                    self.push_screen(dialog, on_delete_reason)  # type: ignore[unused-awaitable]  # Textual opens the screen without an await; nothing here waits for it
            elif picked.target == "paused":
                dialog = ReasonInput(f"Pause task {number}", "Why? It may stay empty. Enter pauses the task.")
                self.push_screen(dialog, on_pause_reason)  # type: ignore[unused-awaitable]  # Textual opens the screen without an await; nothing here waits for it
            else:
                move(picked.target, None)

        self.push_screen(MoveMenu(number, MENU_MOVES[source]), on_pick)  # type: ignore[unused-awaitable]  # Textual opens the screen without an await; nothing here waits for it

    def _job_runs(self, project_name: str, key: RecordKey) -> bool:
        """Return whether a change of the record of the project runs now."""
        return any(job.project_name == project_name and job.key == key for job in self._jobs.values())

    def _run_job(self, key: RecordKey, running: str, failed: str, change: Callable[[str], Notice], *, follow: bool) -> None:
        """Run *change* of the record of the project on the screen in a thread; `on_worker_state_changed` shows its notice.

        *change* takes the project's name. A commit also pushes, and a remote may answer late, so the TUI takes keys
        meanwhile and says *running*. A `PlankitError` of *change* becomes the notice *failed* with the error. While a
        change of a record runs, a new change of that record is dropped, and a change of another record waits for its end.
        """
        project_name = self._project_name
        if project_name is None or self._job_runs(project_name, key):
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
        self._jobs[self.run_worker(run, thread=True, exit_on_error=False)] = StoreJob(project_name, key, follow)

    @staticmethod
    def _commit_notice(done: str, report: CommitReport | None) -> Notice:
        """Return *done* as the notice of a change that made *report*, or a warning when its push failed: the commit is made."""
        if report is not None and report.push_error is not None:
            return f"{done}, but the push failed: {report.push_error}", "warning"
        return done, "information"

    def on_worker_state_changed(self, event: Worker.StateChanged) -> None:
        """Show the notice of a change that `_run_job` started, then list the records again, so the list shows the change.

        The records are listed again only while the project of the change is still on the screen. The cursor follows a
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
            data = node.data if node is not None else None
            on_record = isinstance(data, Task | Procedure | EntryList) and record_key(data) == job.key
            self._load(job.project_name, job.key[1] if job.follow and on_record else None)

    def action_toggle_diff(self) -> None:
        """Switch the right pane between the text of a record and its diff, for the record under the cursor and the next ones."""
        self._diff_view = not self._diff_view
        self._show(self._cursor_record())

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

    def _show(self, record: Record | None) -> None:  # noqa: PLR0915  # one pane shows all kinds of records, as text or as diff
        """Read the record from disk and show it in the right pane; None empties the pane.

        The pane shows the record's header, which only a task has, and its Markdown. In the diff view, a record that
        has a diff is shown as the source of its whole file: a removed line with `-`, an added line with `+`, each in
        its colour. A task is found by its number, so a task that another session moved to another status is still
        shown. A missing file of rejected ideas or of rules shows a line that says so. The focus mode ends when the pane
        gets another record or no text: without the list, the user would not see why the text changed.
        """
        title, header, body, diff = None, "", "", None
        self._has_changes = False
        self._editable = False
        self._status = None
        if record is not None and self._project_name is not None:
            content: RecordContent | None = None
            try:
                if isinstance(record, Task):
                    content = self._core.read_task(self._project_name, record.number)
                elif isinstance(record, Procedure):
                    content = self._core.read_procedure(self._project_name, record.number)
                else:
                    content = self._core.read_entries(self._project_name, record.entries)
            except PlankitError as e:
                self.notify(str(e), severity="error", markup=False)
            if content is not None:
                place = "" if isinstance(record, EntryList) else f"{content.file.parent.name}/"
                title = Content(f"{place}{content.file.name}")
                header = " · ".join(content.header.splitlines())
                body = content.body
                if content.missing and isinstance(record, EntryList):
                    body = f"*No {ENTRIES_NAMES[record.entries].lower()} yet.*"
                diff = content.diff
                self._has_changes = content.changed
                self._editable = not content.missing
                if isinstance(record, Task):
                    self._status = content.file.parent.name
        self._has_diff = diff is not None
        shows_diff = self._diff_view and diff is not None
        self._has_text = shows_diff or bool(body.strip())
        # The first screen holds the pane. `self.query_one` searches the screen on top, and that is a dialog when a
        # commit ends while one is open.
        screen = self.screen_stack[0]
        pane = screen.query_one("#task")
        pane.border_title = title
        header_line = screen.query_one("#header", Static)
        header_line.update(header)
        header_line.set_class(not header or shows_diff, "hidden")
        markdown = screen.query_one(Markdown)
        markdown.update("" if shows_diff else body)  # type: ignore[unused-awaitable]  # Textual updates the text without an await; nothing here waits for it
        markdown.display = not shows_diff
        diff_box = screen.query_one("#diff")
        diff_box.remove_children()  # type: ignore[unused-awaitable]  # Textual removes the lines without an await; nothing here waits for it
        diff_box.display = shows_diff
        if shows_diff and diff is not None:
            blocks = []
            previous_kind = "same"
            # One widget for each run of lines of one kind: its background then fills the width of the diff, and the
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
        shown = (record_key(record) if record is not None else None, shows_diff)
        if self._focus_mode and (not self._has_text or shown[0] != self._shown[0]):
            self._set_focus_mode(on=False)
        if shown != self._shown:
            self._shown = shown
            pane.scroll_home(animate=False)
        self.refresh_bindings()  # Textual asks `check_action` again only now: a move of the cursor changes no focus
