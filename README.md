# plankit

A private, local store of tasks for AI-agent-driven development.

You and your AI agents keep ideas, bug notes, and planned work as tasks:
Markdown files in one folder outside your projects. The `plankit` command
creates the tasks, moves them between statuses, and keeps their history.
A skill teaches the agents to work with them, and a [TUI](#tui) shows
them in the terminal.

plankit also keeps [procedures](#procedures): private instructions for
jobs that you run many times.

plankit is in alpha until version 0.1. Anything may change between two
versions: the commands, the skill, and the layout of the store. After an
upgrade you may have to change your store by hand. plankit has no tests
yet.

plankit needs no specific terminal, editor, or agent. Support for one
tool is optional, and [Integration](https://github.com/pybass/plankit/blob/main/docs/integration.md) describes it.

## Why

Work with AI agents produces ideas, bug notes, plans, and decisions.
They get lost in chat history, or they sit in a public repository where
they do not belong. Then agents repeat the same discussions and the same
mistakes.

## What plankit lets you do

1. Write down an idea or a bug in seconds, before it is lost.
2. Plan a task together with an agent: decisions and steps.
3. Get a review of the task from other agents before you approve it.
4. Approve the task, then give it to an agent to carry out.
5. Get a review of the finished work from other agents before you
   accept it.
6. Keep everything: what was done, what was dropped, and why.
7. Let agents find all of it with a plain search of one folder.
8. Let agents leave a note about a problem they see during other work,
   in an inbox apart from your tasks, until you accept or reject it.
9. See what an agent changed in a task: a diff and the task's history.
10. Keep it private: the tasks are outside the project, so they cannot
    reach its repository.
11. Read the tasks of every project in the terminal, without an editor.
12. Keep a private instruction for a job that you run many times, and
    tell an agent to run it.

plankit is optional. Use a task when it helps, and work without one when
it does not.

## Design

- Every task is a plain Markdown file.
- The files live in one store outside the projects. Each project has a
  folder there, `~/.plankit/projects/<project>/`, with its tasks in
  `tasks/` and its [procedures](#procedures) in `procedures/`. The
  project itself holds no tasks, and the tasks survive when it is
  deleted.
- To keep the store in another place, set `PLANKIT_DIR` to an absolute
  path. Every `plankit` command then uses that folder in place of
  `~/.plankit`. A test of plankit gets its own store this way.
- `<project>` is the name of the project's folder, so every project needs
  a unique name. After you rename a project's folder, rename its folder in
  the store by hand.
- The store is one Git repository. It keeps the history of the tasks of
  all projects, and plain Git commands in `~/.plankit` show it.
- Several agent sessions may work on different tasks of one project at
  the same time. A commit takes only the tasks it names, so one session
  never commits the work of another.
- Agents search the tasks with `rg` and `fd`. A search of the project
  does not reach them: an agent asks `plankit path` for the folder.
- Nothing is deleted, except a finding that you tell an agent to delete,
  and the store's history keeps even that. Closed tasks stay, so a search
  can still find them.
- A skill teaches agents how to write and update the files. Its text is
  inside plankit, so the skill and the commands are always of one
  version. The skill's description tells an agent when to load it: for
  work with a task, and before it designs a change. A project's agent
  rules (`AGENTS.md` or the rules it loads) need no line about plankit.
- Agents need a permission, set once per machine, to read and write
  `~/.plankit`. [Integration](https://github.com/pybass/plankit/blob/main/docs/integration.md) has the settings for
  Claude Code and Codex.
- The TUI is a full client. You can do the work on the tasks in it
  yourself, without an agent, when that is faster. An action that the
  TUI lacks is not built yet: it is not left out by design.

## Tasks

One task is one file: `tasks/<status>/NNNN-slug.md` in the project's
folder in the store. The number is the task's id, so you can say "look at task 18".
Numbers are counted per project. A task starts as a short note: an idea
or a bug. It may grow into decisions and steps, and it keeps the outcome.

When you talk to an agent, you may call a task a plan, an idea, or a
note, in any language: "plan 18" is task 18, and "save an idea" creates
a task.

A task stays short: it holds only what you must agree to. You read all
of it, and that is how you control the work. The agent decides the
details while it works.

The folder is the task's status, so a file listing shows where every task
stands. To change the status, `plankit move` moves the file to another
folder. It also removes each status folder that is empty.

| Folder       | Meaning                                                     |
| ------------ | ----------------------------------------------------------- |
| `inbox/`     | A finding of an agent. It waits for your word.              |
| `new/`       | A note that nobody works on now.                            |
| `planning/`  | The task is being planned, in one session or in several.    |
| `approved/`  | You approved the task. Nobody has started the work.         |
| `doing/`     | The work goes on: building, review, fixes, changes.         |
| `paused/`    | You put the task off on purpose. It keeps all its text.     |
| `closed/`    | The work has ended: the task is done, or you dropped it.    |

You hold two gates: only you approve a task, and only you call it done.
An agent never closes its own work. A task in `doing/` also tells other
agents that this part of the project is changing.

An agent that notices a problem during other work writes it into
`inbox/`, as a finding, and names it in the chat. A finding is not a
task yet: agents do not plan or carry it out. You read the inbox when it
suits you, and decide for each finding. Tell an agent, for example "42
to new", and the finding becomes task 42. Or it is closed as dropped,
with a reason. Or it
is deleted: it leaves the folder, and only the store's history keeps it. A finding takes its number from the same sequence
as the tasks, and the number of a deleted finding is never given again.
Only what you ask for goes straight to `new/`.

An agent does not look through the closed tasks before it files a
finding. So it may file again a problem that you dropped.

A good task that you cannot or do not want to do now goes to `paused/`.
It leaves your way: the TUI folds the group. It keeps all its text, so
the work goes on later from where it stopped. A paused task is
unfinished: agents read it with the other unfinished tasks, and tell you
when a new decision goes against it. An agent never takes it up unasked.

The header has up to five fields:

```markdown
---
created: 2026-12-03
tags: bug
refs: 15, 22
closed: 2026-12-05
result: done
---
```

`refs` names the other tasks to read together with this one. It is
information for you and the agents: it sets no order between tasks.
`closed` is the date you closed the task.

`result` says how the work on a closed task ended: `done`, you accepted
the result, or `dropped`, you decided not to do the task. The status
says where a task is in the work, and how the work ended is another
question, so a field answers it. The outcome in the task says what was
done, or why the task was dropped. A part that was not done is named in
the outcome, not in the field. The path of a closed task does not show
the result, so a search for `^result: dropped` lists the dropped tasks.

`plankit move` writes `closed` and `result`, and removes them when you
return to the task.

A paused task may have one more field, `paused`, with the reason you
named, such as `paused: waits for task 38`. `plankit move` removes it
when the task leaves `paused/`.

Moves between statuses:

- `inbox -> new`, `inbox -> closed` as dropped: you accept or drop a
  finding. Only you decide.
- `new -> planning`: you ask an agent to plan the task.
- `planning -> approved`: you approve the task. Only you can. A task
  with open questions cannot be approved: answer them first.
- `planning -> new`: you put the task aside. Only you decide. The agent
  cuts it back to a note: the idea, the thoughts you ask it to keep, and
  the notes for agents that the idea still needs.
- `approved -> doing`: you ask an agent to carry the task out, and it
  starts.
- `new -> doing`: a small task done without steps.
- `doing -> closed` as done: you accept the result. Only you can, and
  only from `doing`: a task that was not in work has no result to
  accept.
- `approved`, `doing -> planning`: the task no longer holds and must be
  planned again.
- `new`, `planning -> paused`: you pause the task. Only you decide. A
  task in `approved/` or `doing/` cannot be paused.
- `paused -> planning`, `paused -> new`: you take the task up again.
  Only you decide. Back in `planning/`, the agent first checks the
  decisions against the code.
- `new`, `planning`, `approved`, `doing`, `paused -> closed` as
  dropped: only you decide. Work may be dropped at any point.
- `closed -> doing` for a done task, `closed -> new` for a dropped one:
  you return to a task. Only you decide. So a dropped task does not
  reach `doing` past your approval.

You can ask your agent for a review: "review task 18", or "review task
18 with Codex". One request serves two moments. For a task in
`planning/`, it reviews the text of the task before you approve it. For
a task in `doing/`, it reviews the finished work before you call the
task done.

Your agent starts new agents, the reviewers. The agents you name in the
request review, and no others: "with Codex" is Codex alone, and "with
Claude and Codex" is both. When you name none, the agents of the
`default_agents` [setting](#settings) review. Without the setting, it is
one agent of your agent's own kind.

No reviewer has seen the chat. They check the task against the code and
the project's rules, or the work against the task and the rules. They
also check the reasons of the decisions, and your agent tells you about
each wrong reason, even when the decision still holds. In a review of
the text they also give shorter wordings of the title, the first
paragraph, and the decisions, and your agent takes each one that loses
nothing. Your agent fixes small errors in the task, or the defects in
the work, itself. It brings you only what needs your decision, as
numbered proposals.

`tags` come from a closed list. Each tag has a description that tells an
agent when the tag fits. An agent adds only the tags of the list, and
when none fits, it adds none. plankit has one tag of its own, `bug`. You
add your own tags in the [settings](#settings). A tag that already
stands in a task and is not in the list stays, and nothing fails on it.

## Procedures

A procedure is a private instruction for a job that you run many times:

- Study how other tools solve what the project solves, and look for
  ideas.
- Do one fixed kind of refactoring.
- Check the docs again after the tools they describe get new versions.

A task does not fit such a job: it is written for one run and ends in
`closed/`. A procedure is a record of its own. It has no status, and its
numbers are apart from the tasks: procedure 1 and task 1 are two
records. plankit keeps only private procedures. An instruction that may
be public is a skill in the project's repository.

One procedure is one file: `procedures/NNNN-slug.md` in the project's
folder in the store. It holds a title, a short description, the
instruction, and the notes for agents.

You write a procedure with an agent, in the chat: say what the job is,
read the agent's draft, and ask for changes, in any session. Then tell
an agent "run procedure 1". You read the instruction, and through it you
control every run, so it stays short. An agent changes it only when you
agree.

The notes for agents hold what is worth keeping from a run and does not
fit the instruction, often an idea that you do not want. An agent writes
a note when you say so: "we do not want this, save it to the notes". A
bare "no" may mean "not now", so the agent saves nothing. At the end of
a run the agent proposes its own notes once. An agent follows the notes
in every run. When it thinks a note is wrong, it says so and asks you.

A run leaves no record in the procedure. Its result is an edit in the
project or a task. A new or changed procedure waits for your "commit",
as a task does.

The [TUI](#tui) does not show the procedures yet. Read them in your
editor.

## Install

plankit runs on macOS and Linux, and it needs Git. The skill tells the
agents to search the tasks with `rg` and `fd`, so install ripgrep and fd
too.

```
uv tool install plankit
```

plankit needs Python 3.15. uv downloads it when you do not have it.

Then install the skill for each agent that will work with the tasks.
Give the folder where the agent keeps its skills:

```
plankit skill install ~/.claude/skills
```

[Integration](https://github.com/pybass/plankit/blob/main/docs/integration.md) names the folder of Claude Code and
the folder of Codex. The command writes one small file there,
`plankit/SKILL.md`, a stub. The stub holds the skill's name and
description, and tells the agent to take the text of the skill from
`plankit skill show`. So after an upgrade of plankit the agents follow
the new skill. You install the stub again only when a version changes
it.

When `plankit` in that folder already holds something else, such as
your own file, a link, or the stub of another version, the command stops
and names what it found. To replace it, run the command again with
`--force`. A folder is then removed with all its files.

### Upgrade to 0.0.10

Version 0.0.10 has one status, `closed`, in place of `done` and
`cancelled`. A closed task has a `result` line in its header: `done` or
`dropped`.

- Change your store by hand before you or an agent run a command of
  the new version: until then it does not list the tasks in `done/` and
  `cancelled/`, and it refuses to move them. In the `tasks` folder of
  each project, write the `result` line at the end of the header of
  each task in `done/` and `cancelled/`, and move the tasks to a new
  `closed` folder. Leave out a folder that the project does not have.
  For a project with the name `shop`:

  ```
  cd ~/.plankit/projects/shop/tasks
  perl -0pi -e 's/\n---\n/\nresult: done\n---\n/' done/*.md
  perl -0pi -e 's/\n---\n/\nresult: dropped\n---\n/' cancelled/*.md
  mkdir closed
  mv done/*.md cancelled/*.md closed
  rmdir done cancelled
  ```

  Then commit the change. The commit takes every uncommitted change in
  the tasks and the procedures of all projects:

  ```
  git -C ~/.plankit add --all projects
  git -C ~/.plankit commit -m "move the closed tasks into closed folders"
  ```

- The stub of the skill did not change: do not install the skill again.
- A key of your terminal, a script, or your own notes may name `done`
  or `cancelled` as a status. `plankit move 18 done` is now
  `plankit move 18 closed --result done`.

### Upgrade to 0.0.9

Version 0.0.9 adds [procedures](#procedures). It keeps the tasks of a
project in a `tasks` folder inside the project's folder in the store.

- Change your store by hand before you or an agent run a command of
  the new version: until then it finds no tasks, and it gives a new task
  the number 1. In each folder of `~/.plankit/projects`, put all that it
  holds into a new `tasks` folder. For a project with the name `shop`:

  ```
  cd ~/.plankit/projects
  mv shop shop-old
  mkdir shop
  mv shop-old shop/tasks
  ```

  Then commit the move. The commit takes every uncommitted change in
  the tasks of all projects:

  ```
  git -C ~/.plankit add --all projects
  git -C ~/.plankit commit -m "move the tasks into tasks folders"
  ```

- The stub of the skill is new. Install the skill again for each agent,
  with `--force`, for example
  `plankit skill install --force ~/.claude/skills`.
- `plankit path` prints the `tasks` folder. When you open the tasks in
  Zed with the command of
  [Integration](https://github.com/pybass/plankit/blob/main/docs/integration.md#zed), take its new form.

### Upgrade to 0.0.4

Version 0.0.4 calls each record a task, not a plan.

- Its stub is new. Install the skill again for each agent, with
  `--force`, for example
  `plankit skill install --force ~/.claude/skills`.
- The TUI takes `--task` in place of `--plan`. Change a key of your
  terminal that runs `plankit --plan`.
- A line about plankit in your agent rules is no longer needed: the
  skill's description tells the agent when to load the skill. Remove the
  line, or change "plans" in it to "tasks".

## Usage

Run `plankit init` once in each project. The project must be a Git
repository.

```
plankit init
```

It creates the project's folder in the store, and the store itself when
it is missing. It writes nothing into the project.

Agents use eleven more commands:

```
plankit path
plankit new fix-login-bug
plankit move 18 doing
plankit commit 18 -m "add steps"
plankit delete 42
plankit procedure path
plankit procedure new study-other-tools
plankit procedure commit 1 -m "add a note"
plankit tags
plankit config
plankit skill show
```

`plankit path` prints the project's task folder, and `plankit path 18`
prints the file of task 18.

`plankit new` creates a task file in `new/` under the next free number
and prints its path. The file holds only the header with today's date,
and the agent writes the rest. Two sessions that run it at the same
moment get different numbers. With `--inbox`, it creates a finding in
`inbox/`.

`plankit move` moves a task to another status and prints its new path.
It refuses a move that is not in the list of [moves](#tasks), and names
the allowed ones. It also refuses to approve a task while its
`## Open questions` section has any text. A move to `closed` needs
`--result done` or `--result dropped`, and the command refuses it
without one: with an optional result, an agent that forgets it would
mark a dropped task as done, and nothing would show the mistake. It
cannot check that you gave
your word for a move: that stays a rule for the agent.

`plankit commit` commits the changes in the tasks it names to the
store's history, with the message.

`plankit delete` deletes a finding from `inbox/` and commits the
deletion at once. It refuses a task in any other status. It first
commits the finding's text, so the store's history keeps it, and a
deletion by mistake can be undone with Git.

`plankit procedure path`, `plankit procedure new`, and
`plankit procedure commit` do for the [procedures](#procedures) what
`plankit path`, `plankit new`, and `plankit commit` do for the tasks. A
new procedure file is empty.

These eight stop when the project's folder is missing, so a renamed
project cannot quietly get an empty set of tasks.

`plankit tags` prints the list of [tags](#tasks), each with its
description. `plankit config` prints the [settings](#settings).
`plankit skill show` prints the skill. `plankit skill show review` and
`plankit skill show procedure` print the rules of a review and of a
procedure, which the skill keeps apart.

An agent commits a task's text only on your word: "commit", a word that
settles the task, which is "approve", "done", "drop", "put it aside",
"pause", or "to new" and "delete" for a finding, or a request for a review of a
task in `planning/`. The commit
before that review makes the diff after it show only what the review
changed. A review of the work commits nothing. So a new or changed task
stays an uncommitted change in the store, where you find, read, and
edit it, until you decide. You can also commit a task yourself, with
one key of the [TUI](#tui).

`plankit move` makes the commit for a word that settles the task: a move
to `approved`, `paused`, or `closed` is committed at once, with the
task's uncommitted text: no unread edit hides in a folded group of the
TUI. So is the move from `inbox` to `new`, which
accepts a finding. So is the move from `planning` to `new`: the commit
keeps the full text in the history, and the agent cuts the task after
it, so you see the cut as a diff. Any other move is committed
only when the task has no uncommitted change. That commit holds the move
and none of the task's text, except the `closed` and `result` lines that
a return removes and the `paused` line that a move out of `paused/` removes.
After it your editor shows the task's later edits as a diff,
not as a new file. A task with uncommitted text is moved and waits for
your "commit". The message of the commit is the status change, such as
`planning -> approved`, or `doing -> closed (done)`.

To see what changed, use Git in the store:

```
git -C ~/.plankit log -p -- projects/<project>
```

To see the tasks beside the code in the Zed editor, read
[Integration](https://github.com/pybass/plankit/blob/main/docs/integration.md#zed). To name each Claude Code session
after the task it works on, and to open that task with one key, read
[Integration](https://github.com/pybass/plankit/blob/main/docs/integration.md#claude-code).

## TUI

Run `plankit` with no command to read the tasks in the terminal:

```
plankit
```

The left side lists the tasks of the current project by status: `doing`,
`approved`, `planning`, `new`, the findings of `inbox`, then `paused`
and `closed`, which are folded until you open them. In `closed`, a `✓`
before the title marks a task that is done, a `✗` a task that was
dropped, and a `?` a task whose header names no result. Inside a status, the task with the latest
change comes first: an edit of its text, also one that is not committed,
or a move to this status. A commit is no change. The order uses the time
the file was last saved, so after the store is restored with
`git clone` it says little until the tasks change again. A `●` marks a
task with uncommitted changes. The right side shows the selected task. The TUI
changes the store in two ways: `C` commits a task, and `m` moves it to
another status or deletes a finding.

| Key     | What it does                                                  |
| ------- | ------------------------------------------------------------- |
| `↑` `↓` | Move between the tasks and the statuses.                      |
| `Enter` | On a status: open or fold it. On a task: go to its text.      |
| `Esc`   | Go back from the text to the list.                            |
| `e`     | Open the task under the cursor in your editor.                |
| `m`     | Open the menu of moves of the task under the cursor.          |
| `C`     | Commit the uncommitted changes of the task under the cursor.  |
| `d`     | Switch between the text of a task and its diff.               |
| `[` `]` | In the diff: scroll to the previous or the next change.       |
| `p`     | Switch to another project of the store.                       |
| `r`     | Read the list of tasks again.                                 |
| `q`     | Quit.                                                         |

In the text of a task, the arrow and page keys scroll it. The letter
keys and `[` `]` work on the Russian layout too.

`e` runs the command in `$VISUAL`, or in `$EDITOR` when `$VISUAL` is
not set. The TUI waits until the command ends and then reads the task
again. An editor with its own window must wait too, such as
`code --wait` or `zed --wait`.

The diff shows what changed in a task since its last commit, so you see
what an agent wrote before you say "commit". It is the whole file as its
source, the header included: a removed line is red with `-`, an added
line is green with `+`. The diff stays on while you move between the
tasks, until you press `d` again. A task with nothing to compare shows
its text, and the line of keys has no `d` on it: a task with the same
text as in its last commit, and a task that was never committed.

`C`, the capital letter, commits the task under the cursor at once,
without a question. It works from the list and from the text. It is the
commit that `plankit commit` makes, for this task alone, with the
message `saved`, and it pushes when the store has a
[backup](#backup). The TUI says "Committing task 31…", and "Task 31
committed" when the commit is made: with a backup that is a moment
later, and the TUI takes keys meanwhile. The `●` of the task then leaves
the list. The task is committed as it is on disk, which may be newer
than the text on the screen. On a task without uncommitted changes the
line of keys has no `C`, and the key does nothing.

`m` opens a menu with the moves of the task under the cursor. It offers
only the moves that are your word and need no edit of the task after
them:

| Status     | Moves in the menu                             |
| ---------- | --------------------------------------------- |
| `inbox`    | `n` to new: accept the finding; `d` delete it |
| `new`      | `p` to paused                                 |
| `planning` | `a` to approved; `p` to paused                |
| `doing`    | `d` to closed, as done                        |
| `paused`   | `p` to planning                               |

A task in `approved/` or `closed/` has no move in the menu,
and the line of keys has no `m` on it. To drop a task, or to start
work on it, ask an agent: it writes the reason or does the work. Pick a
move with its letter, or with the arrows and `Enter`; `Esc` closes the
menu. The pick is the confirmation: the move is made at once, as
`plankit move` makes it, and the cursor follows the task to its new
status. So a paused task with uncommitted text moves to `planning`
without a commit, and waits for `C`. Every other move of the menu is
committed and pushed. A pause first asks for the reason
in one line. It may stay empty. A reason goes into the `paused` field of
the task. When a move is refused, for example the approval of a task
with open questions, the TUI shows the message.

To open the TUI with the cursor on one task, give its number:

```
plankit --task 31
```

The status of that task is opened when it is folded. When the project
has no task with that number, the TUI opens as usual and says so.

The TUI reads a task from disk each time you select it, so you see what
an agent changed without a restart. A new task, or a task that changed
its status, shows in the list after `r`.

When the current folder has no tasks in the store, the TUI opens with
the list of projects. Without a terminal, for example in a script,
`plankit` prints the help.

To try another theme, press `ctrl+p` and choose "Theme". The theme you
pick holds until you quit. To keep it, write its name into the `theme`
[setting](#settings).

## Settings

The settings are in one file that you write by hand:
`~/.plankit/config.toml`. They hold for all projects. Without the file,
every setting has its default.

```toml
[review]
default_agents = ["claude", "codex"]

[tui]
theme = "nord"

[tags]
cli = "The task changes a command."
tui = "The task changes the TUI."
```

`default_agents` names the agents that review when your request names
none. With `["codex"]`, a review that you ask from Claude is done by
Codex alone. "Without Codex" in a request leaves that agent out of one
review. The default is an empty list: one agent of your agent's own kind
reviews.

An agent you add here runs in every review of every project. It may
spend your money or usage limit, and it reads the task and the project's
code.

`theme` names the theme that the TUI starts with. The themes come with
Textual, the library of the TUI: dark ones such as `nord`, light ones
such as `solarized-light`, and `ansi-dark` and `ansi-light`, which use
the colours of your terminal. [TUI](#tui) tells how to see all the names
and try them. Without the setting, the TUI starts in Textual's default
theme, or in the theme that Textual's `TEXTUAL_THEME` environment
variable names. The setting wins over the variable.

`[tags]` adds your tags to the list that `plankit tags` prints. The
description tells an agent when the tag fits, so write it for the agent.
A tag name is lowercase Latin letters and digits, with one hyphen
between words, such as `data-import`. It starts with a letter and has at
most 30 characters. A description is one line of text. A tag with the
name `bug` replaces the description of plankit's own `bug`. Without the
table, the list holds `bug` alone.

`plankit config` prints each setting: the value from the file, or the
default. Every `plankit` command reads the file. A mistake in it, such as
a misspelled key, stops every command with an error until you fix the
file. One mistake does not: a `theme` that is not the name of a theme.
The TUI then starts as it does without the setting, and shows a message
with the wrong name.

plankit does not commit the file. To keep it in the store's history and
in the [backup](#backup), commit it with Git:

```
git -C ~/.plankit add config.toml
git -C ~/.plankit commit -m "config"
```

## Backup

The store is on one disk. To keep a copy of it, create a private
repository on a Git host, here named `plankit-store`, and add it to the
store as a remote. The tasks are private, and plankit cannot check that
the repository is private too.

```
git -C ~/.plankit remote add origin git@github.com:<you>/plankit-store.git
git -C ~/.plankit push -u origin HEAD
```

From then on, `plankit commit`, `plankit move`, `plankit delete`,
`plankit procedure commit`, and the `C` and `m` keys of the [TUI](#tui)
push after each commit they make. When the push fails, for
example with no network, the commit stays, you get a warning, and the
next commit of any of them pushes it too.

The copy holds only what is committed. A new or changed task that is not
committed yet is only on your disk, and so is a `config.toml` that you
have not committed.

The copy is for one machine: plankit never pulls from it. To get the
store back on a new disk:

```
git clone git@github.com:<you>/plankit-store.git ~/.plankit
```

## License

[MIT](https://github.com/pybass/plankit/blob/main/LICENSE)
