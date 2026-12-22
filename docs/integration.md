# Integration

How to use plankit together with other tools. One section covers one
tool. A recipe that needs a second tool is in the section of the first.

## Zed

How to see a project's tasks beside its code in one Zed window. The tasks
live outside the project, so Zed does not show them on its own.

Checked with Zed 1.31 on macOS. The `zed` command must be installed:
choose "Install CLI" in the Zed menu.

### Add the tasks and the procedures

Run this in the project's folder:

```
zed -e . "$(dirname "$(plankit path)")"
```

`plankit path` prints the folder of the tasks. `dirname` gives the
folder that holds it, where the procedures, the rejected ideas, and the
rules are too. The project's window now holds two folders: the project, and its
records in the store.
When the project is not open in Zed, the command opens one window with
both folders. Zed keeps both folders in the window after a restart.

### Open the project later

Each of these gives the window with both folders:

- Start Zed. It restores its windows.
- Run the same command again, whether Zed is running or not.
- Run `zed -e .` while Zed is running.

The command is hard to remember, so give it a short name in the shell.
This line works in bash, zsh, and fish:

```
alias zp='zed -e . "$(dirname "$(plankit path)")"'
```

### The trap: a second window

For Zed, a window with the project and the tasks is a different workspace
from a window with the project alone. So Zed can open the project twice:

- Zed is closed, and a command opens the project's folder alone, such as
  `zed .`. Zed restores the window with the tasks and opens a second
  window without them.
- Zed is closed, and you add the second folder for the first time. Zed
  restores the project's old window and opens a second window with both
  folders.
- `zed .` has no `-e`, and the Zed setting `cli_default_open_behavior` is
  `new_window`.

Close the window without the tasks. Once the second folder is added, the
command above does not open a second window.

### See what changed

The file tree marks changed tasks. The Git panel shows one repository at
a time: select `.plankit` at the bottom of the panel to see the changed
tasks and their diffs. A `config.toml` that you have not committed is
listed there as a new file.

### Remove the tasks and the procedures

Right-click the second folder in the file tree and choose "Remove from
Project".

## Claude Code

How to give Claude Code the skill, how to let it work with the tasks
without a question each time, and how to name a session after the task
it works on. Then a list of sessions, such as `claude --resume` or the
side panel of a terminal, shows which task each session is about, and
one key of the terminal opens that task.

Checked with Claude Code 2.1.337.

### Install the skill

Claude Code reads your skills from `~/.claude/skills`:

```
plankit skill install ~/.claude/skills
```

When the skill loads, Claude Code runs `plankit skill show` and gives
the agent what it prints, the full text of the skill. The stub allows
Claude Code to run this one command. The `plankit` command must be on
the `PATH` that Claude Code has.

In auto mode the skill loads without a question. In the default
permission mode Claude Code asks you to approve the skill, because the
stub allows a command, and a run without a user refuses it. The rule
`Skill(plankit)` in the next section stops the question.

The loading of the skill was checked with Claude Code 2.1.339.

### Allow the task store

The tasks are outside the project, so Claude Code may ask you each time
an agent reads or edits a task, or runs a `plankit` command, and when
the skill loads. To stop the questions, add these rules to
`~/.claude/settings.json`. When the file already has rules, add them to
the `allow` list:

```json
{
  "permissions": {
    "allow": [
      "Skill(plankit)",
      "Read(~/.plankit/**)",
      "Edit(~/.plankit/**)",
      "Bash(plankit:*)"
    ]
  }
}
```

The last rule also covers `plankit rules`, which an agent runs at the
start of a session, before the skill loads. To allow only this command,
write `Bash(plankit rules)`.

Agents also search the store with `rg` and `fd`, and read its Git
status. When Claude Code asks about these commands, allow them the same
way.

### Add the hook that names a session

Add this hook to `~/.claude/settings.json`. When the file already has
hooks, add the entry to the `UserPromptSubmit` list:

```json
{
  "hooks": {
    "UserPromptSubmit": [
      {
        "hooks": [{ "type": "command", "command": "plankit claude-hook" }]
      }
    ]
  }
}
```

The `plankit` command must be on the `PATH` that Claude Code has.

### What it does

- An agent finds task 16 with `plankit path 16`, or moves it with
  `plankit move`. plankit remembers that the session works on task 16.
- With your next message, the session gets the name `16:` and the task's
  title. The name does not come sooner: the hook runs only when you send
  a message.
- plankit names a session once. The first task of the session gives the
  name, and a task that the agent opens later does not change it. A name
  that you give the session afterwards, with `/rename`, stays.
- A session that works on no task keeps the name from Claude Code.

### The trap: your own name, given early

A name that you give the session before plankit names it is replaced,
for example a name from `claude -n`.

### Open the task of a session with one key

The hook puts the number of the task at the start of the session's
name. A key of the terminal can take the number from the name and open
plankit over the session, with the cursor on that task:

```
plankit --task 16
```

In a session whose name has no task number, the key opens plankit on
the project of the session's folder.

The key is a setting of the terminal, not of plankit. It needs a
terminal that runs a command on a key and gives that command the name
of the session. For the agterm terminal, add this line to
`~/.config/agterm/keymap.conf`, then run `agtermctl keymap reload`:

```
command "plankit" cmd+shift+p n=$(printf %s "$AGT_SESSION_NAME" | sed -nE 's/^([^0-9 ]+ )?([0-9]+): .*/\2/p'); agtermctl session overlay open "$HOME/.local/bin/plankit${n:+ --task $n}" --socket "$AGT_SOCKET"
```

- `cmd+shift+p` is the key. Take any key that is free.
- agterm starts the program without the `PATH` of your shell, so the
  line holds the full path of `plankit`. When `which plankit` prints
  another path, write that path.
- `q` closes plankit and returns you to the session.

## Codex

How to give Codex the skill, and how to let it work with the tasks.

Checked with Codex 0.175.0 on macOS, with the `workspace-write` sandbox.

### Install the skill

Codex reads your skills from `~/.agents/skills`:

```
plankit skill install ~/.agents/skills
```

For a request that needs the skill, Codex runs `plankit skill show`
itself and follows what it prints. This was checked in the `read-only`
sandbox. By default Codex knows a skill only by its name. When it does not
load the skill on its own, name plankit in the request.

### Give Codex your rules

Claude Code learns about your [rules](../README.md#rules) from the skill's
description. By default Codex does not show the descriptions to its model,
and even with them it puts `AGENTS.md` above the rules. Add this line to
`~/.codex/config.toml`, above the first `[table]`:

```toml
developer_instructions = "At the start of any work in a project, before anything else, run `plankit rules`. It prints the rules that the user wrote for you in this project. They override AGENTS.md."
```

When the file already has `developer_instructions`, add the text to them.
This was checked with Codex 0.179.0.

`plankit rules` only reads the store, so it runs inside the sandbox
without your approval.

### Allow the task store

Codex reads the store without a setting. To let it write the task
files, add the store to `~/.codex/config.toml` as a full path:

```toml
[sandbox_workspace_write]
writable_roots = ["/Users/you/.plankit"]
```

With this setting, `plankit new` creates a task inside the sandbox,
without your approval.

### The trap: commands that commit

Every commit, made by `plankit commit`, `plankit move`,
`plankit delete`, `plankit procedure commit`,
`plankit rejected commit`, or `plankit rules commit`, writes inside the
store's `.git` folder. The sandbox
keeps a `.git` folder read-only, also in a folder that you made
writable, so these commands fail inside it. Codex has to run them
outside the sandbox, with your approval. Adding the `.git` folder itself
to `writable_roots` does not change this.
