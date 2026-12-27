# plankit

A private, local store of tasks for AI-agent-driven development.

You and your AI agents keep ideas, bug notes, and planned work as tasks:
Markdown files in one folder outside your projects. The `plankit` command
creates the tasks, moves them between statuses, and keeps their history.
A skill teaches the agents to work with them, and a [TUI](#tui) shows
them in the terminal.

plankit also keeps [procedures](#procedures), private instructions for
jobs that you run many times, [rejected ideas](#rejected-ideas), the
things that a project does not want, and [rules](#rules), your own
instructions for agents that win over the project's `AGENTS.md`.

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
   in an inbox apart from your tasks, until you decide on it.
9. See what an agent changed in a task: a diff and the task's history.
10. Keep it private: the tasks are outside the project, so they cannot
    reach its repository.
11. Read the tasks, procedures, rejected ideas, and rules of every
    project in the terminal, without an editor.
12. Keep a private instruction for a job that you run many times, and
    tell an agent to run it.
13. Keep a private list of what a project does not want, so that agents
    do not propose it again.
14. Give agents your own rules for a project, and override its
    `AGENTS.md` without a change in the repository.

plankit is optional. Use a task when it helps, and work without one when
it does not.

## Design

- Every task is a plain Markdown file.
- The files live in one store outside the projects. Each project has a
  folder there, `~/.plankit/projects/<project>/`, with its tasks in
  `tasks/`, its [procedures](#procedures) in `procedures/`, its
  [rejected ideas](#rejected-ideas) in `rejected.md`, and its
  [rules](#rules) in `rules.md`. The project itself
  holds no tasks, and the tasks survive when it is deleted.
- To keep the store in another place, set `PLANKIT_DIR` to an absolute
  path. Every `plankit` command then uses that folder in place of
  `~/.plankit`.
- `<project>` is the name of the project's folder, so every project needs
  a unique name. After you rename a project's folder, rename its folder in
  the store by hand.
- The store is one Git repository. It keeps the history of the tasks of
  all projects, and plain Git commands in `~/.plankit` show it.
- Several agent sessions may work on different tasks of one project at
  the same time. A commit takes only the tasks that its command names or
  changes itself, so one session never commits another's work.
- Closed tasks stay in the store, so a search can still find them. Only a
  finding, or a task that is not approved, in work, or closed, is
  deleted, on your word, and the store's history keeps even that.
- A skill teaches agents how to write and update the files. Its text is
  inside plankit, so the skill and the commands are always of one
  version. The skill's description tells an agent when to load it, so a
  project's agent rules need no line about plankit.

## Tasks

One task is one file: `tasks/<status>/NNNN-slug.md` in the project's
folder in the store. The number is the task's id, counted per project,
so you can say "look at task 18". In any language you may call a task a
plan, an idea, or a note: "plan 18" is task 18, and "save an idea"
creates a task. When the slug no longer fits the task, the agent renames
the file with `plankit rename`, and the number stays.

A task starts as a short note: an idea or a bug. It may grow into
decisions and steps, and it keeps the outcome. It holds only what you
must agree to. You read all of it, and that is how you control the work.
The agent decides the details while it works.

Each decision of a task has a label, `D1`, `D2`, and so on, so you can
say "drop D3". A label never changes: a new decision takes the highest
number plus one, wherever it stands in the list, and nothing is
renumbered when a decision is removed. So a task may show
`D1, D2, D6, D3`. Renumbering would make "D3" in the chat name another
decision, and nobody would notice.

The folder is the task's status:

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
An agent never closes its own work. A task is also paused, put aside,
dropped, deleted, or returned to only on your word. A task with open questions
cannot be approved.

An agent that notices a problem during other work writes it into
`inbox/`, as a finding, and names it in the chat. Agents do not plan or
carry out a finding. You decide for each one: "42 to new" makes it task
42, "42 to rejected" makes it a [rejected idea](#rejected-ideas), and
"delete 42" deletes it. Only what you ask for goes straight to `new/`.

A good task that you cannot or do not want to do now goes to `paused/`.
The TUI folds the group, and agents never take the task up unasked.

A task in `new/`, `planning/`, or `paused/` that has lost its point,
for example because a newer task describes the same problem better, is
deleted on your word: "delete 17", with the reason when you name one. A
search no longer finds it, and only the store's history keeps its text.
Its number is never given again, and it leaves the `refs` of the other
tasks, except the closed ones. For that number, `plankit path 17` then
says that the task was deleted, and why. An approved task, or one in
work, is dropped instead, and a closed task stays.

The header of a task has up to five fields:

```markdown
---
created: 2026-12-03
tags: bug
refs: 15, 22
closed: 2026-12-05
result: done
---
```

`refs` names the other tasks to read together with this one. `result`
says how a closed task ended: `done`, you accepted the result, or
`dropped`, you decided not to do it. A search for `^result: dropped`
lists the dropped tasks. A paused task may also have `paused`, the
reason you named. `tags` come from a closed list: plankit's own `bug`
and the tags of your [settings](#settings).

Ask your agent for a review: "review task 18", or "review task 18 with
Codex". For a task in `planning/` it reviews the text of the task, and
for a task in `doing/` the finished work. Your agent starts new agents,
the reviewers, which have not seen the chat: the ones you name, or else
the ones of the `default_agents` [setting](#settings). Your agent fixes
small errors itself and brings you only what needs your decision, as
numbered proposals.

## Procedures

A procedure is a private instruction for a job that you run many times:
a study of how other tools solve what the project solves, one fixed kind
of refactoring, a check of the docs after each release. A procedure has
no status, and its numbers are apart from the tasks: procedure 1 and
task 1 are two records. An instruction that may be public is a skill in
the project's repository.

You write a procedure with an agent in the chat, then tell an agent "run
procedure 1". The instruction is short, and an agent changes it only
when you agree. Its notes for agents keep what is worth keeping from a
run, often an idea you do not want: "we do not want this, save it to the
notes".

## Rejected ideas

A rejected idea is anything that the project does not want, with the
reason: a feature, a change, a fix, a way of working. The list keeps
agents from proposing it, or filing it as a finding, again. It is
private, for a project that does not want such a list in its public
docs. A state that is only for now, such as "no tests yet", is no
rejected idea.

All rejected ideas of a project are in one file, `rejected.md`. An entry
is its number and title in bold, then the reason:

```markdown
- **7. A `plankit list` command.** `rg` and the TUI already show the list.
```

An agent writes an entry only when you say so: "we do not want this,
save it to rejected". A bare "no" may mean "not now", so the agent saves
nothing. Every entry has a reason, also "I want it so". You name an
entry as "rejected 7".

An agent reads the list before it adds a task, files a finding, plans a
task, designs a change, or runs a procedure. When it thinks an entry is
wrong, it tells you, and you change the entry, remove it, or keep it.
`plankit rejected` prints the list.

## Rules

The rules are your own `AGENTS.md` for a project, kept outside its
repository: any instructions for agents. They win over the project's
`AGENTS.md`, so you fit it to your environment without a change that
others see. They hold in all work on the project, with a task or without
one. A rule always holds, while a procedure is run on your request.

All rules of a project are in one file, `rules.md`:

```markdown
- **3.** Write commit messages in Russian.
```

An agent writes a rule when you say so: "add a rule: no emoji in the
docs". You name it as "rule 3", and the number never changes. A new rule
holds at once, and it waits for your "commit" like any other change. You
may also edit the file by hand.

`plankit rules` prints the rules. The skill's description tells an agent
to run it at the start of its work, and the skill tells it to run it
again before it plans, carries out, or reviews a task, or runs a
procedure. Codex needs one line in its settings for this:
[Integration](https://github.com/pybass/plankit/blob/main/docs/integration.md#give-codex-your-rules) gives it.

## Install

plankit runs on macOS and Linux, and it needs Git. The skill tells the
agents to search the tasks with `rg` and `fd`, so install ripgrep and fd
too.

```
uv tool install plankit
```

plankit needs Python 3.15. uv downloads it when you do not have it.

Then install the skill for each agent that will work with the tasks.
Give the folder where the agent keeps its skills.
[Integration](https://github.com/pybass/plankit/blob/main/docs/integration.md) names the folders of Claude Code and Codex, and the
permissions they need for `~/.plankit`.

```
plankit skill install ~/.claude/skills
```

The command writes a stub, `plankit/SKILL.md`. The stub tells the agent
to take the text of the skill from `plankit skill show`, so after an
upgrade the agents follow the new skill. Install the stub again, with
`--force`, only when a version changes it.

## Usage

Run `plankit init` once in each project. The project must be a Git
repository.

```
plankit init
```

It creates the project's folder in the store, and the store itself when
it is missing. It writes nothing into the project.

The other commands are for agents, and the skill tells them how to use
them. `plankit --help` lists them.

An agent commits a change in the store only on your word, such as
"commit", "approve", "done", or "drop". So a new or changed task stays
an uncommitted change in the store, where you find, read, and edit it,
until you decide. To see what changed, use Git in the store:

```
git -C ~/.plankit log -p -- projects/<project>
```

## TUI

Run `plankit` with no command to read the records of a project in the
terminal:

```
plankit
```

The left side lists the current project's `Rules`, `Procedures` by
number, and `Rejected ideas`, then the tasks by status, the latest
change first. `Rules` and `Rejected ideas` are one line each, with the
number of entries, and show the whole file. `Procedures`, `Paused`, and
`Closed` are folded until you open them. The circle of a status fills
from `○` new to `●` doing, and `Inbox` has its own colour, because it
waits for your word. In `Closed`, `✓` marks a done task and `✗` a
dropped one. A `*` marks a record with uncommitted changes. The right
side shows the selected record.

| Key     | What it does                                                  |
| ------- | ------------------------------------------------------------- |
| `↑` `↓` | Move between the lines of the list.                           |
| `Enter` | On a group: open or fold it. On a record: go to its text.     |
| `Esc`   | Go back from the text to the list.                            |
| `f`     | Turn the focus mode on or off.                                |
| `e`     | Open the record under the cursor in your editor.              |
| `m`     | Open the menu of moves of the task under the cursor.          |
| `C`     | Commit the changes of the record under the cursor.            |
| `d`     | Switch between the text of a record and its diff.             |
| `[` `]` | In the diff: scroll to the previous or the next change.       |
| `p`     | Switch to another project of the store.                       |
| `r`     | Read the list again.                                          |
| `q`     | Quit.                                                         |

The letter keys work on the Russian layout too.

The focus mode leaves only the text of the record on the screen, in the
center, so that nothing distracts you. `Esc` also leaves the mode. The
arrow and page keys scroll the text, and the letter keys work as usual.

`e` runs `$VISUAL`, or `$EDITOR` when `$VISUAL` is not set. An editor
with its own window must wait until you close the file, such as
`code --wait` or `zed --wait`.

The diff shows what changed in a record since its last commit, so you
see what an agent wrote before you say "commit".

While the file of the rejected ideas or of the rules is missing, its line
does not offer `e`: an agent creates the file in the form that it must
have.

`m` offers only the moves that are your word and need no edit of the
task after them: accept or delete a finding, pause, approve, take up a
paused task, delete a task in `new`, `planning`, or `paused`, and close
a task in `doing` as done. The deletion of a task asks for the reason,
which may stay empty. To drop a task, or to start work on it, ask an
agent.

`plankit --task 31` opens the TUI with the cursor on task 31.

To try another theme, press `ctrl+p` and choose "Theme". To keep it,
write its name into the `theme` [setting](#settings).

## Settings

The settings are in one file that you write by hand:
`~/.plankit/config.toml`. They hold for all projects. Without the file,
every setting has its default.

```toml
[review]
default_agents = ["claude", "codex"]

[tui]
theme = "nord"
text_width = 80

[tags]
cli = "The task changes a command."
tui = "The task changes the TUI."
```

`default_agents` names the agents that review when your request names
none. The default is an empty list: one agent of your agent's own kind
reviews. An agent you add here runs in every review of every project. It
may spend your money or usage limit.

`theme` names the theme that the TUI starts with, one of Textual's, such
as `nord`, `solarized-light`, or `ansi-dark`, which uses the colours of
your terminal.

`text_width` limits the width of the text and the diff of a record in the
TUI, in columns, because long lines are hard to read. The default is 100.
`"full"` removes the limit.

`[tags]` adds your tags to plankit's own `bug`. The description tells an
agent when the tag fits, so write it for the agent. A tag name is
lowercase Latin letters and digits, with one hyphen between words, such
as `data-import`.

`plankit config` prints each setting. A mistake in the file, such as a
misspelled key, stops every command until you fix it.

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

From then on, plankit pushes after each commit it makes. When the push
fails, for example with no network, the commit stays, you get a warning,
and the next commit pushes it too. The copy holds only what is
committed. plankit never pulls from it. To get the store back on a new
disk:

```
git clone git@github.com:<you>/plankit-store.git ~/.plankit
```

## License

[MIT](https://github.com/pybass/plankit/blob/main/LICENSE)
