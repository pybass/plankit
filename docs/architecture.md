# Architecture

The rules that guide a change to the code. What plankit does is in the
[README](../README.md).

## Layers

- `core/` is the whole application without an interface: the task store
  and every operation on it.
- A client, `cli/` or `tui/`, is thin. It takes the input, calls `Core`,
  and shows the result. No rule of the application is written in a
  client, so every client behaves the same.
- A client imports `core`. `core` never imports a client, and no client
  imports another. One exception: the CLI imports the TUI to start it.

## Core

- One `Core` class holds every operation. It has no data-access layer
  and no feature services: the tasks, the procedures, the rejected
  ideas, and the rules are small, and they share the store and its
  commits.
- `Core` is built from the store's folder. `core` picks that folder for
  the user: the one that `PLANKIT_DIR` names, or `~/.plankit`. A client
  never picks it, so all clients work with the same store.
- `Core` reads and checks the store's config file when it is built. A
  client takes the settings from `Core` and never reads the file, so a
  mistake in the file stops every client the same way.
- One `Core` works with the whole store, not with one project. An
  operation on one project takes the project's name, and `Core` finds
  that name for a directory.
- `core` never prints and never exits. It returns data and raises
  `PlankitError`. Each client shows the message its own way.
- Only `core` runs Git in the store.

## Skill

- The skill is in the package, in `src/plankit/skill/`, so a build of
  plankit carries the skill that fits its commands. `core` reads these
  files, and no other code does. An edit of them reaches an agent only
  when the user installs the new build.
- An agent gets the text from `plankit skill show`, never from a file:
  a part of the skill names another part by its command.
- The stub is the only file in an agent's skill folder, and the only
  one with frontmatter. The skill's description has one home, the stub.
  A user installs the stub once, so a change of the stub reaches a user
  only after a new `plankit skill install`.
- plankit does not know where an agent keeps its skills. The user gives
  the folder, and [Integration](integration.md) names the folders.

## CLI

- The CLI is built on cyclopts. One module in `cli/commands/` holds one
  command, and the docstring of the command is its help.
- The launcher builds `Core` and gives it to a command that has a `core`
  parameter. A command never builds its own.
- `main()` is the only place that turns a `PlankitError` into an exit.
- With no command, the launcher starts the TUI. Without a terminal it
  prints the help instead: an agent or a script that runs a bare
  `plankit` must not hang in a TUI.

## TUI

- The TUI is built on Textual. The CLI imports it with `lazy from`, so
  Textual loads only when the TUI opens, and the commands stay fast.
- The TUI keeps no copy of the store. It asks `Core` for a record each
  time it shows the record, and for the lists on a reload: another
  session may change or move a task at any moment.
- A `PlankitError` in the TUI becomes a message on the screen, never an
  exit.
- The TUI checks the name of the theme from the settings. `core` cannot:
  only Textual knows the names, and `core` never loads it. A wrong name
  becomes a message on the screen, and it stops no command.
- The TUI may change the store. Every change is an operation of `Core`,
  the same one that the CLI calls.
