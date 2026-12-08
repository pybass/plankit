# Integration

How to use plankit together with other tools. One section covers one
tool. A recipe that needs a second tool is in the section of the first.

## Zed

How to see a project's plans beside its code in one Zed window. The plans
live outside the project, so Zed does not show them on its own.

Checked with Zed 1.31 on macOS. The `zed` command must be installed:
choose "Install CLI" in the Zed menu.

### Add the plan folder

Run this in the project's folder:

```
zed -e . "$(plankit path)"
```

The project's window now holds two folders: the project and its plans.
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
alias zp='zed -e . "$(plankit path)"'
```

### The trap: a second window

For Zed, a window with the project and the plans is a different workspace
from a window with the project alone. So Zed can open the project twice:

- Zed is closed, and a command opens the project's folder alone, such as
  `zed .`. Zed restores the window with the plans and opens a second
  window without them.
- Zed is closed, and you add the plan folder for the first time. Zed
  restores the project's old window and opens a second window with both
  folders.
- `zed .` has no `-e`, and the Zed setting `cli_default_open_behavior` is
  `new_window`.

Close the window without the plans. Once the plan folder is added, the
command above does not open a second window.

### See what changed

The file tree marks changed plans. The Git panel shows one repository at
a time: select `.plankit` at the bottom of the panel to see the changed
plans and their diffs. A `config.toml` that you have not committed is
listed there as a new file.

### Remove the plan folder

Right-click the plan folder in the file tree and choose "Remove from
Project".

## Claude Code

How to give Claude Code the skill, how to let it work with the plans
without a question each time, and how to name a session after the plan
it works on. Then a list of sessions, such as `claude --resume` or the
side panel of a terminal, shows which plan each session is about, and
one key of the terminal opens that plan.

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

### Allow the plan store

The plans are outside the project, so Claude Code may ask you each time
an agent reads or edits a plan, or runs a `plankit` command, and when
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

- An agent finds plan 16 with `plankit path 16`, or moves it with
  `plankit move`. plankit remembers that the session works on plan 16.
- With your next message, the session gets the name `16:` and the plan's
  title. The name does not come sooner: the hook runs only when you send
  a message.
- plankit names a session once. The first plan of the session gives the
  name, and a plan that the agent opens later does not change it. A name
  that you give the session afterwards, with `/rename`, stays.
- A session that works on no plan keeps the name from Claude Code.

### The trap: your own name, given early

A name that you give the session before plankit names it is replaced,
for example a name from `claude -n`.

### Open the plan of a session with one key

The hook puts the number of the plan at the start of the session's
name. A key of the terminal can take the number from the name and open
plankit over the session, with the cursor on that plan:

```
plankit --plan 16
```

In a session whose name has no plan number, the key opens plankit on
the project of the session's folder.

The key is a setting of the terminal, not of plankit. It needs a
terminal that runs a command on a key and gives that command the name
of the session. For the agterm terminal, add this line to
`~/.config/agterm/keymap.conf`, then run `agtermctl keymap reload`:

```
command "plankit" cmd+shift+p n=$(printf %s "$AGT_SESSION_NAME" | sed -nE 's/^([^0-9 ]+ )?([0-9]+): .*/\2/p'); agtermctl session overlay open "$HOME/.local/bin/plankit${n:+ --plan $n}" --socket "$AGT_SOCKET"
```

- `cmd+shift+p` is the key. Take any key that is free.
- agterm starts the program without the `PATH` of your shell, so the
  line holds the full path of `plankit`. When `which plankit` prints
  another path, write that path.
- `q` closes plankit and returns you to the session.

## Codex

How to give Codex the skill, and how to let it work with the plans.

Checked with Codex 0.174.0 on macOS, with the `workspace-write` sandbox.

### Install the skill

Codex reads your skills from `~/.agents/skills`:

```
plankit skill install ~/.agents/skills
```

For a task that needs the skill, Codex runs `plankit skill show` itself
and follows what it prints. This was checked in the `read-only` sandbox.

### Allow the plan store

Codex reads the store without a setting. To let it write the plan
files, add the store to `~/.codex/config.toml` as a full path:

```toml
[sandbox_workspace_write]
writable_roots = ["/Users/you/.plankit"]
```

### The trap: commands that write Git data

`plankit new` and every commit, made by `plankit commit` or
`plankit move`, write inside the store's `.git` folder. The sandbox
keeps a `.git` folder read-only, also in a folder that you made
writable, so these commands fail inside it. Codex has to run them
outside the sandbox, with your approval. Adding the `.git` folder itself
to `writable_roots` does not change this.
