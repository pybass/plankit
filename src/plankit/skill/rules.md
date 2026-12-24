# Rules

A part of the plankit skill. The skill itself, which `plankit skill show`
prints, holds the rules that this part relies on: the store and the
commits.

A rule is the user's own instruction for agents in this project. It
always holds, while a procedure is run on request. The rules win over the
project's agent rules, such as `AGENTS.md`: the user writes them to
override it without a change in the repository.

The rules may be private. Never copy their text or numbers into commits,
pull requests, code comments, or tracked files.

## The file

All rules of the project are in one file. `plankit rules path` prints its
path. Never build the path yourself. The file is missing while the
project has no rule: create it with the first one, and start it with the
heading.

```markdown
# Rules

- **3.** Write commit messages in Russian.
```

- A rule is one list item: its number in bold, then the text. The number
  stays inside the bold text, so that a Markdown view does not renumber
  the rules.
- The user names a rule as "rule 3". A number never changes. A new rule
  goes at the end and takes the highest number plus one.
- A rule is followed without a reason. Write one only when the user gives
  it. Never ask for one, and never invent one.
- Write simple English, whatever language the user speaks. Never include
  secrets.

## Writing a rule

- Add, change, or remove a rule only on the user's word, as in "add a
  rule: no emoji in the docs". When it is not clear whether the user
  means a rule here or a line in `AGENTS.md`, ask.
- Read the other rules first. It may be better to change one of them than
  to add a new one. When the new rule goes against another, tell the
  user.
- A new rule holds at once, before any commit: follow it from now on.
- Name the rule in the reply: `rule 3: text`.

## Committing

A new or changed rule stays an uncommitted change in the store until the
user says "commit". On "commit", when this session changed the file,
commit it together with the session's other changes:

`plankit commit 18 --rules -m "add rule 3"`

With no task to commit, leave the task numbers out. `--rules` commits the
whole file, so it may take a rule that another session wrote. After a
commit, say that the rules were committed.
