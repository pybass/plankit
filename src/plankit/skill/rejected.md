# Rejected ideas

A part of the plankit skill. The skill itself, which `plankit skill show`
prints, holds the rules that this part relies on: the store, the
findings, and the commits.

A rejected idea is anything that the project does not want, with the
reason: a feature, a change, a fix, a way of working. The entry keeps
agents from proposing it, or filing it as a finding, again. As a rule it
is rejected for good: the entry holds until the user changes or removes
it. A state of the project that is only for now, such as "no tests yet",
is not a rejected idea.

The rejected ideas are private. Never copy their text or numbers into
commits, pull requests, code comments, or tracked files.

## The file

All rejected ideas of the project are in one file. `plankit rejected
path` prints its path. Never build the path yourself. The file is
missing while the project has no rejected idea: create it with the
first entry, and start it with the heading and the paragraph below.

```markdown
# Rejected ideas

What this project does not want, each with the reason. An agent
does not propose them, and does not file them as findings. An entry may
be stale or wrong: an agent that thinks so tells the user, who changes
the entry, removes it, or keeps it. These ideas are private: never copy
them or their numbers into commits, pull requests, code comments, or
tracked files.

- **7. A `plankit list` command.** `rg` and the TUI already show the list.
```

- An entry is one list item: its number and title in bold, then the
  reason. The title says what the project does not want. The number
  stays inside the bold text, so that a Markdown view does not renumber
  the entries.
- The user names an entry as "rejected 7". A number never changes. A new
  entry goes at the end and takes the highest number plus one.
- An entry has no date.
- Write simple English, whatever language the user speaks. Never include
  secrets.

## Writing an entry

- Write an entry only when the user says so, as in "we do not want
  this, save it to rejected". A bare "no" may mean "not now": write
  nothing, and do not ask about it.
- Every entry has a reason. Any reason counts, also "the user wants it
  so": it tells an agent that only the user can lift the rejection. When
  the user names no reason, ask for it. Never invent one.
- Change or remove an entry only on the user's word.
- Name the entry in the reply: `rejected 7: title`.

## A finding that becomes a rejected idea

When the user rejects a finding for good, as in "42 to rejected", write
the entry from the finding, with the user's reason. Then delete the
finding with `plankit delete 42`: the user's word covers the deletion.
A finding that is only deleted leaves no entry, so an agent may file it
again.

## Committing

A new or changed entry stays an uncommitted change in the store until
the user says "commit". On "commit", when this session changed the file,
commit it together with the session's tasks and procedures:

`plankit commit 18 --rejected -m "add rejected 7"`

With no task to commit, leave the task numbers out. `--rejected` commits
the whole file, so it may take an entry that another session wrote. After
a commit, say that the rejected ideas were committed.
