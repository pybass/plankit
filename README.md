# plankit

A private, local store of plans and notes for AI-agent-driven development.

You and your AI agents keep ideas, bug notes, and plans as Markdown
files in one folder outside your projects. The `plankit` command creates
the plans, moves them between statuses, and keeps their history. A skill
teaches the agents to work with them, and a [TUI](#tui) shows them in
the terminal.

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
2. Grow an idea into a short plan together with an agent.
3. Get a review of the plan from other agents before you approve it.
4. Approve the plan, then give it to an agent to carry out.
5. Get a review of the finished work from other agents before you
   accept it.
6. Keep everything: what was done, what was cancelled, and why.
7. Let agents find all of it with a plain search of one folder.
8. Let agents leave a note about a problem they see during other work.
9. See what an agent changed in a plan: a diff and the plan's history.
10. Keep it private: the plans are outside the project, so they cannot
    reach its repository.
11. Read the plans of every project in the terminal, without an editor.

plankit is optional. Use a plan when it helps, and work without one when
it does not.

## Design

- Every plan is a plain Markdown file.
- The files live in one store outside the projects:
  `~/.plankit/projects/<project>/`. A project folder holds no plans, and
  the plans survive when it is deleted.
- To keep the store in another place, set `PLANKIT_DIR` to an absolute
  path. Every `plankit` command then uses that folder in place of
  `~/.plankit`. A test of plankit gets its own store this way.
- `<project>` is the name of the project's folder, so every project needs
  a unique name. After you rename a project's folder, rename its folder in
  the store by hand.
- The store is one Git repository. It keeps the history of the plans of
  all projects, and plain Git commands in `~/.plankit` show it.
- Several agent sessions may work on different plans of one project at
  the same time. A commit takes only the plans it names, so one session
  never commits the work of another.
- Agents search the plans with `rg` and `fd`. A search of the project
  does not reach them: an agent asks `plankit path` for the folder.
- Nothing is deleted. Finished and cancelled plans stay, so a search can
  still find them.
- A skill teaches agents how to write and update the files. Its text is
  inside plankit, so the skill and the commands are always of one
  version. Agent rules (`AGENTS.md` or the rules it loads) tell every
  agent that the plans exist.
- Agents need a permission, set once per machine, to read and write
  `~/.plankit`. [Integration](https://github.com/pybass/plankit/blob/main/docs/integration.md) has the settings for
  Claude Code and Codex.
- The TUI is a full client. You can do the work on the plans in it
  yourself, without an agent, when that is faster. An action that the
  TUI lacks is not built yet: it is not left out by design.

## Plans

One plan is one file: `<status>/NNNN-slug.md` in the project's folder in
the store. The number is the plan's id, so you can say "look at plan 18".
Numbers are counted per project. A plan starts as a short note: an idea,
a bug, or something an agent noticed. It may grow into decisions and
steps, and it keeps the outcome.

A plan stays short, about one screen. You read all of it, and that is how
you control the work. The agent decides the details while it works.

The folder is the plan's status, so a file listing shows where every plan
stands. To change the status, `plankit move` moves the file to another
folder. It also removes each status folder that is empty.

| Folder       | Meaning                                                     |
| ------------ | ----------------------------------------------------------- |
| `new/`       | A note that nobody works on now.                            |
| `planning/`  | The plan is being worked out, in one session or in several. |
| `approved/`  | You approved the plan. Nobody has started the work.         |
| `doing/`     | The work goes on: building, review, fixes, changes of plan. |
| `done/`      | You accepted the result. The outcome is written.            |
| `cancelled/` | You decided not to do it. The reason is written.            |

You hold two gates: only you approve a plan, and only you call it done.
An agent never closes its own work. A plan in `doing/` also tells other
agents that this part of the project is changing.

The header has up to four fields:

```markdown
---
created: 2026-12-03
tags: bug
refs: 15, 22
closed: 2026-12-05
---
```

`refs` names the other plans to read together with this one. It is
information for you and the agents: it sets no order between plans.
`closed` is the date you called the plan done or cancelled it.
`plankit move` writes it, and removes it when you return to the plan.

Moves between statuses:

- `new -> planning`: you ask an agent to work the plan out.
- `planning -> approved`: you approve the plan. Only you can.
- `planning -> new`: you put the plan aside. Only you decide. The agent
  cuts it back to a note: the idea, the thoughts you ask it to keep, and
  the checked facts that the idea still needs.
- `approved -> doing`: you ask an agent to carry the plan out, and it
  starts.
- `new -> doing`: a small plan done without steps.
- `doing -> done`: you accept the result. Only you can.
- `approved`, `doing -> planning`: the plan no longer holds and must be
  worked out again.
- `new`, `planning`, `approved`, `doing -> cancelled`: only you decide.
- `done -> doing`, `cancelled -> new`: you return to a plan.

You can ask your agent for a review: "review plan 18", or "review plan
18 with Codex". One request serves two moments. For a plan in
`planning/`, it reviews the text of the plan before you approve it. For
a plan in `doing/`, it reviews the finished work before you call the
plan done.

Your agent starts new agents, the reviewers. The agents you name in the
request review, and no others: "with Codex" is Codex alone, and "with
Claude and Codex" is both. When you name none, the agents of the
`default_agents` [setting](#settings) review. Without the setting, it is
one agent of your agent's own kind.

No reviewer has seen the chat. They check the plan against the code and
the project's rules, or the work against the plan and the rules. Your
agent fixes small errors in the plan, or the defects in the work,
itself. It brings you only what needs your decision, as numbered
proposals.

`tags` come from a closed list. Each tag has a description that tells an
agent when the tag fits. An agent adds only the tags of the list, and
when none fits, it adds none. plankit has one tag of its own, `bug`. You
add your own tags in the [settings](#settings). A tag that already
stands in a plan and is not in the list stays, and nothing fails on it.

## Install

plankit runs on macOS and Linux, and it needs Git. The skill tells the
agents to search the plans with `rg` and `fd`, so install ripgrep and fd
too.

```
uv tool install plankit
```

plankit needs Python 3.15. uv downloads it when you do not have it.

Then install the skill for each agent that will work with the plans.
Give the folder where the agent keeps its skills:

```
plankit skill install ~/.claude/skills
```

[Integration](https://github.com/pybass/plankit/blob/main/docs/integration.md) names the folder of Claude Code and
the folder of Codex. The command writes one small file there,
`plankit/SKILL.md`, a stub. The stub holds the skill's name and
description, and tells the agent to take the text of the skill from
`plankit skill show`. So after an upgrade of plankit the agents follow
the new skill, and you do not install the stub again.

When `plankit` in that folder already holds something else, such as
your own file or a link, the command stops and names what it found. To
replace it, run the command again with `--force`. A folder is then
removed with all its files.

## Usage

Run `plankit init` once in each project. The project must be a Git
repository.

```
plankit init
```

It creates the project's folder in the store, and the store itself when
it is missing. It writes nothing into the project. Then it prints a short
text to add to the agent rules.

Agents use seven more commands:

```
plankit path
plankit new fix-login-bug
plankit move 18 doing
plankit commit 18 -m "add steps"
plankit tags
plankit config
plankit skill show
```

`plankit path` prints the project's plan folder, and `plankit path 18`
prints the file of plan 18.

`plankit new` creates a plan file in `new/` under the next free number
and prints its path. The file holds only the header with today's date,
and the agent writes the rest. Two sessions that run it at the same
moment get different numbers.

`plankit move` moves a plan to another status and prints its new path.
It refuses a move that is not in the list of [moves](#plans), and names
the allowed ones. It cannot check that you gave your word for a move:
that stays a rule for the agent.

`plankit commit` commits the changes in the plans it names to the
store's history, with the message.

These four stop when the project's folder is missing, so a renamed
project cannot quietly get an empty set of plans.

`plankit tags` prints the list of [tags](#plans), each with its
description. `plankit config` prints the [settings](#settings).
`plankit skill show` prints the skill, and `plankit skill show review`
prints the rules of a review, which the skill keeps apart.

An agent commits a plan's text only on your word: "commit", a word that
settles the plan, which is "approve", "done", "cancel", or "put it
aside", or a request for a review of a plan in `planning/`. The commit
before that review makes the diff after it show only what the review
changed. A review of the work commits nothing. So a new or changed plan
stays an uncommitted change in the store, where you find, read, and
edit it, until you decide. You can also commit a plan yourself, with
one key of the [TUI](#tui).

`plankit move` makes the commit for a word that settles the plan: a move
to `approved`, `done`, or `cancelled` is committed at once, with the
plan's uncommitted text. So is the move from `planning` to `new`:
the commit keeps the full text in the history, and the agent cuts the
plan after it, so you see the cut as a diff. Any other move is committed
only when the plan has no uncommitted change. That commit holds the move
and none of the plan's text, except the `closed` line that a return
removes. After it your editor shows the plan's later edits as a diff,
not as a new file. A plan with uncommitted text is moved and waits for
your "commit". The message of the commit is the status change, such as
`planning -> approved`.

To see what changed, use Git in the store:

```
git -C ~/.plankit log -p -- projects/<project>
```

To see the plans beside the code in the Zed editor, read
[Integration](https://github.com/pybass/plankit/blob/main/docs/integration.md#zed). To name each Claude Code session
after the plan it works on, and to open that plan with one key, read
[Integration](https://github.com/pybass/plankit/blob/main/docs/integration.md#claude-code).

## TUI

Run `plankit` with no command to read the plans in the terminal:

```
plankit
```

The left side lists the plans of the current project by status: `doing`,
`approved`, `planning`, `new`, then `done` and `cancelled`, which are
folded until you open them. Inside a status, the plan with the latest
change comes first: an edit of its text, also one that is not committed,
or a move to this status. A commit is no change. The order uses the time
the file was last saved, so after the store is restored with
`git clone` it says little until the plans change again. A `●` marks a
plan with uncommitted changes. The right side shows the selected plan. The TUI
changes the store in one way only: `C` commits a plan.

| Key     | What it does                                                  |
| ------- | ------------------------------------------------------------- |
| `↑` `↓` | Move between the plans and the statuses.                      |
| `Enter` | On a status: open or fold it. On a plan: go to its text.      |
| `Esc`   | Go back from the text to the list.                            |
| `C`     | Commit the uncommitted changes of the plan under the cursor.  |
| `d`     | Switch between the text of a plan and its diff.               |
| `[` `]` | In the diff: scroll to the previous or the next change.       |
| `p`     | Switch to another project of the store.                       |
| `r`     | Read the list of plans again.                                 |
| `q`     | Quit.                                                         |

In the text of a plan, the arrow and page keys scroll it.

The diff shows what changed in a plan since its last commit, so you see
what an agent wrote before you say "commit". It is the whole file as its
source, the header included: a removed line is red with `-`, an added
line is green with `+`. The diff stays on while you move between the
plans, until you press `d` again. A plan with nothing to compare shows
its text, and the line of keys has no `d` on it: a plan with the same
text as in its last commit, and a plan that was never committed.

`C`, the capital letter, commits the plan under the cursor at once,
without a question. It works from the list and from the text. It is the
commit that `plankit commit` makes, for this plan alone, with the
message `saved`, and it pushes when the store has a
[backup](#backup). The TUI says "Committing plan 31…", and "Plan 31
committed" when the commit is made: with a backup that is a moment
later, and the TUI takes keys meanwhile. The `●` of the plan then leaves
the list. The plan is committed as it is on disk, which may be newer
than the text on the screen. On a plan without uncommitted changes the
line of keys has no `C`, and the key does nothing.

To open the TUI with the cursor on one plan, give its number:

```
plankit --plan 31
```

The status of that plan is opened when it is folded. When the project
has no plan with that number, the TUI opens as usual and says so.

The TUI reads a plan from disk each time you select it, so you see what
an agent changed without a restart. A new plan, or a plan that changed
its status, shows in the list after `r`.

When the current folder has no plans in the store, the TUI opens with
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
cli = "The plan changes a command."
tui = "The plan changes the TUI."
```

`default_agents` names the agents that review when your request names
none. With `["codex"]`, a review that you ask from Claude is done by
Codex alone. "Without Codex" in a request leaves that agent out of one
review. The default is an empty list: one agent of your agent's own kind
reviews.

An agent you add here runs in every review of every project. It may
spend your money or usage limit, and it reads the plan and the project's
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
store as a remote. The plans are private, and plankit cannot check that
the repository is private too.

```
git -C ~/.plankit remote add origin git@github.com:<you>/plankit-store.git
git -C ~/.plankit push -u origin HEAD
```

From then on, `plankit commit`, `plankit move`, and the `C` key of the
[TUI](#tui) push after each commit they make. When the push fails, for
example with no network, the commit stays, you get a warning, and the
next commit of any of them pushes it too.

The copy holds only what is committed. A new or changed plan that is not
committed yet is only on your disk, and so is a `config.toml` that you
have not committed.

The copy is for one machine: plankit never pulls from it. To get the
store back on a new disk:

```
git clone git@github.com:<you>/plankit-store.git ~/.plankit
```

## License

[MIT](https://github.com/pybass/plankit/blob/main/LICENSE)
