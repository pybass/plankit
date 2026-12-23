The project's private tasks live outside the project, in one store for all
projects: `~/.plankit/projects/<project>/tasks/`. A task starts as a short note:
an idea or a bug. It may grow into decisions and steps, and it keeps the
outcome. One Markdown file per task, in a folder named after its status.
A problem that you notice on your own waits in the inbox as a finding
until the user accepts it. A closed task is never deleted, so old
decisions stay searchable. Only a finding, or a task in `new/`,
`planning/`, or `paused/`, is deleted, on the user's word.

These tasks are not your built-in task list or todo list. The user may
call a task a plan, an idea, a note, or a task, in any language: "plan
18" is task 18, and "save an idea" creates a task.

plankit is optional. The user may work with a task or without one, and
both are normal. Do not push the user to write a task.

The tasks are private. Never copy their text or numbers into commits, pull
requests, code comments, or tracked files.

## The user's rules

`plankit rules` prints the user's own rules for agents in this project,
or nothing when there are none. They win over the project's `AGENTS.md`,
and they hold in work without a task too. Run the command now, if you
have not yet. Run it again before you plan a task, carry one out, review,
or run a procedure: the rules may have changed.

Before you write, change, or commit a rule, run `plankit skill show
rules` and read all that it prints.

## The task folder

Run `plankit path` from the project before you work with the tasks. It
prints the folder with this project's tasks. Below, `<tasks>` stands for that folder.
Never build the path yourself: in a Git worktree the folder name is not
the project's name.

If the command stops because the folder is missing, tell the user and
stop. Only the user decides between `plankit init` for a new project and
renaming the old folder after the project was renamed. Never create the
folder yourself.

## Committing changes

The store is a Git repository. A new or changed task stays an
uncommitted change there, where the user finds it and reads it, until
the user decides. So commit a task only on the user's word.
`plankit move` commits a change of status itself: see "Status". Commit
only in these two cases:

- The user says "commit". Commit the tasks, the procedures, the
  rejected ideas, and the rules that this session changed. See
  "Procedures", "Rejected ideas", and "The user's rules".
- The user asks for a review of a task in `planning/`. The request is
  the user's word for a commit of that task: commit it before the review
  starts. See "Review of a task".

Leave every other change uncommitted: a new task, a new finding, the
text you write while a task is planned, and your edits during the work.

`plankit commit 18 -m "add steps"`

The command takes the numbers of the tasks and commits only those tasks,
edits the user made by hand included. The message says what changed, in a
few words; the command puts the task numbers in front of it.

Several sessions may work on different tasks of the project at the same
time. Pass only the numbers of tasks that this session changed or that
the user's word names: a change in any other task is not yours to commit.

When you change a task other than the one under work, name it in the same
reply, so the user knows before saying "commit". After a commit, name the
committed tasks.

To see which tasks have uncommitted changes, run
`git -C <tasks> status --short -uall .`. Run no Git command that writes
in the store.

## Task file

`<tasks>/<status>/NNNN-slug.md`

- `<status>` is one of seven folders: `inbox`, `new`, `planning`,
  `approved`, `doing`, `paused`, `closed`. The folder is the
  task's status; the file has no status field. Never make any other
  folder.
- `NNNN` is the task number, four digits. It is the task's id: "task 18"
  is `0018-*.md`.
- `slug` is three to six lowercase words that name the topic, joined by
  hyphens.
- Move the file only with `plankit move`, and rename it only with
  `plankit rename`. See "Renaming the file".

Create every task with `plankit new <slug>`, for example
`plankit new cache-lost-on-restart`. The command creates the file in
`new/` under the next free number and prints its path. The file holds the
header with today's date: write the tags, the title, and the text into
it. Never pick a number or create a task file yourself: two sessions
could take the same number.

```markdown
---
created: 2026-12-03
tags: bug
refs: 15, 22
closed: 2026-12-05
result: done
---
# Title

What and why: short, simple, and clear.

## Decisions
## Open questions
## Later
## Steps
## Outcome
## Notes for agents (may be stale or wrong, not decisions or approvals)
```

The header has these five fields, `paused` below, and no others. Only
`created` is always there: never write a field that has no value.

- `tags`: see "Tags".
- `refs`: the numbers of the other tasks of this project without which
  this task is misread, not every task that the text names. Write them
  without leading zeros. Add a task when you find one during the work on
  this task, and keep it when it is closed. `refs` is
  information: it sets no order and forbids nothing. When a listed task
  affects a decision of this task, say how in the text.
- `closed`: the date the user closed the task. `plankit move` writes
  and removes it: never do it yourself. Leave the date at the start of
  Outcome as it is: it says when the work ended.
- `result`: how the work on a closed task ended. `done`: the user
  accepted the result. `dropped`: the user decided not to do the task.
  It follows the user's word: judge nothing yourself. A part that was
  not done is named in Outcome, not in the field.
  `plankit move` writes and removes the field: never do it yourself.
- `paused`: why a task in `paused/` waits, such as
  `paused: waits for task 38`. Write it only when the user names a
  reason. See "Pausing a task". `plankit move` removes it when the task
  leaves `paused/`.

Before you plan a task, carry it out, or review it, read the tasks in
its `refs`. When the task needs something from a listed task that does
not exist yet, tell the user. The user decides what to do first.

The first paragraph is the whole body of a fresh task. Later it is the
summary. Keep the title and the first paragraph true as the task grows.
The sections appear only when needed, in this order.

- **Decisions**: what the work will do, as the user agreed it. Say what
  the user will see, not how the code does it. What the work will not do
  at all is a decision too, if an agent might do it. Keep the reason that
  was stated for a decision with it: a reviewer needs it to judge the
  decision. The reason of your proposal counts when the user accepts the
  proposal, unless they reject the reason or give another one: then keep
  theirs, if any. When none was stated, write none, and never invent one.
  Leave an answer out of the task when no agent would do otherwise
  without it, such as "no mockup" when nobody asked for one. Any other
  answer that settles something is a decision, also when the user only
  accepted your proposal.
  Start each decision with a label in bold, `**D1.**`, `**D2.**`, and so
  on: the user names a decision by it, as in "drop D3". A label never
  changes, and a new decision takes the highest label of the list plus
  one, wherever it stands. So never renumber, also when the list has gaps
  or its labels stand out of order: "D3" in the chat would then name
  another decision, and nobody would notice.
- **Open questions**: only what the user must answer now. Each one has a
  label, `Q1`, `Q2`, and so on, and your proposed answer. See "Asking
  questions".
- **Later**: what we know about and do not decide or build now: a small
  part of the feature, or a question about it. One line for each. Write
  what is worth remembering, not every edge case you can think of. The
  list is a record, and nobody has to act on it. It differs from "Decided
  without you", which lists choices you made: nobody has decided the
  items of Later. See "First version first".
- **Steps**: a few checkboxes. A step names a result the user can check,
  not the edits that lead to it.
- **Outcome**: starts with the date. What was done, what was not done and
  why, and the commits. Then the list "Decided without you": what the
  task did not say and you chose.
- **Notes for agents**: facts and traps, written from the first day of
  planning to the end of the work. Write only what another agent could
  easily miss or would spend time finding again: a place in the code that
  a search finds is no note. No decisions and no reasoning. The user need
  not read it. Write the heading in full, as above: it warns an agent
  that reads the task without this skill.
  A note may be stale or wrong: check it against the code, the docs, or a
  run before you rely on it. A note never counts as a decision or as the
  user's approval.

Write simple English, whatever language the user speaks. Keep only
established facts and decisions: no chat history, no record of a debate.
Never include secrets.

Write the task for the user. They read all of it, and that is how they
control the work. Shorter is better, but a task has no target length:
one with many needed decisions is long. Leave out what the agent doing
the work can decide alone, such as file names, function names, commands,
and the order of edits.

The user reads the title, the first paragraph, and Decisions first: keep
them short, simple, and clear. When they are wordy, the user stops
reading and just agrees. Before each edit of one of them, think how to
say it in fewer and simpler words:

- Write the meaning, not the user's words: the user may be wordy.
- Before you add a decision, read the others: it may be better to change
  one of them than to add a new one.
- Shorten only when you are sure that nothing is lost: no knowledge,
  idea, or meaning, and no reason, condition, or exception. Valuable
  information comes first, brevity second.
- This is a rule for the wording. What the agent doing the work can
  decide alone still stays out of the task.

## Renaming the file

The topic of a task may change so much that the file name no longer says
what the task is about. When you plan this task or carry it out, rename
the file without asking: `plankit rename 18 <slug>`. Rename any other
task, or for better wording, only on the user's word: a rename changes
the path that an editor and other sessions hold.

The command changes only the slug and prints the new path. From then on
use the new path. Never write to the old one: that would make a second
file with the same number. The command commits nothing: the new name
waits for the next commit of the task. Give the old and the new name in
your reply.

## Status

- `inbox/`: a finding, a problem that an agent noticed on its own. It
  waits for the user's word. A finding is not a task: do not count it
  among the unfinished tasks, and do not plan or carry it out. Its number
  comes from the same sequence as the tasks, and it keeps the number when
  it becomes a task.
- `new/`: a note that nobody works on now. It is the first stage of a
  task, whatever its age: a task returned from `planning/`, `paused/`,
  or `closed/` is here too.
- `planning/`: the task is being planned, in one session or in several.
- `approved/`: the user approved the task. Nobody has started the work.
- `doing/`: the work goes on, in one session or in many: building,
  review, fixes, changes the user asks for. The task stays here until the
  user calls it done.
- `paused/`: the user put the task off on purpose. It keeps all its
  text, so the work goes on later from where it stopped. It is
  unfinished, but nobody works on it.
- `closed/`: the work on the task has ended. The `result` field says
  how. For `done`, Outcome says what happened. For `dropped`, Outcome
  says why.

The user holds two gates: only the user approves a task, and only the user
calls it done. Never close a task on your own, even when every step is
ticked.

To change the status, run `plankit move 18 approved`, never `mv`. A move
to `closed` needs the result, and the command refuses the move without
it: `plankit move 18 closed --result done`, or `--result dropped`. The
command prints the task's new path. After a move, use the new path. Never
write to the old one: that would make a second file with the same number.
A number lives in one folder only.

The command commits the task itself and says whether it did: always on a
move to `approved`, `paused`, or `closed`, and on
`planning -> new` and `inbox -> new`, with the task's uncommitted text,
and on any other move only when the task has no uncommitted change.

Allowed moves, and who decides:

- `inbox -> new`: only on the user's explicit word, such as "42 to
  new". The finding becomes a task.
- `new -> planning`: the user asks to plan the task, or to record a
  decision or a question in it.
- `planning -> approved`: only on the user's explicit approval, and only
  when no open question is left.
- `planning -> new`: only on the user's explicit word. See "Putting a
  task aside".
- `approved -> doing`: you, when the user asks to carry the task out and
  you start.
- `new -> doing`: you, when the user asks to do a small task that has no
  Steps.
- `doing -> closed` as `done`: only on the user's explicit word. Only a
  task in `doing` can be closed as `done`: a task that was not in work
  has no result to accept.
- `approved`, `doing -> planning`: the task no longer holds and must be
  planned again. Move it and tell the user.
- `new`, `planning -> paused`: only on the user's explicit word. See
  "Pausing a task". A task in `approved/` or `doing/` cannot be paused.
- `paused -> planning`, `paused -> new`: only on the user's explicit
  word. See "Pausing a task".
- `new`, `planning`, `approved`, `doing`, `paused -> closed` as
  `dropped`: only on the user's explicit word. See "Dropping a task".
- `closed -> doing` for a task with `result: done`, `closed -> new` for
  one with `result: dropped`: only on the user's explicit word. Keep
  the old Outcome.

Only on the user's explicit word, delete a finding, or a task in `new/`,
`planning/`, or `paused/`, with `plankit delete 42`. See "Deleting a
task".

A task in `new/`, `approved/`, or `paused/` is not a request to work on
it. Never take up a paused task unasked.

A task in `new/` has no Decisions, Open questions, Later, or Steps. Move
it to `planning/` before you add any of them.

## Tags

Tags stand on one line of the header, separated by commas. They come
from a closed list: the tag `bug`, which comes with plankit, and the
user's tags. The user writes them in the `[tags]` table of the store's
`config.toml`, and they hold for all projects. A user's tag with the
name `bug` replaces the one of plankit.

Before you tag a task, run `plankit tags`. It prints each tag with a
description that says when the tag fits.

- Add only the tags that `plankit tags` prints, and only when the
  description fits the task.
- When no tag fits, add none. Do not propose a new tag: only the user
  adds a tag to the list.
- A tag that already stands in a task and is not in the list stays.
  Leave it as it is.

## Finding tasks

A search of the project does not reach the tasks. Always give the folder.

- Task 18: `plankit path 18`. Find a task by its number only this way:
  the command stops when the number has no file, or more than one. For
  a deleted task it says so: see "Deleting a task".
- Every task, with its status in the path: `fd -e md . <tasks>`
- In some statuses: `fd -e md . <tasks> | rg '/(new|doing)/'`. Never
  search in one status folder: an empty one is removed.
- Titles: `rg '^# ' <tasks>`
- A tag: `rg '^tags:.*\bbug\b' <tasks>`
- The tasks that refer to task 18: `rg '^refs:.*\b18\b' <tasks>`
- The dropped tasks: `rg '^result: dropped' <tasks>`
- A topic: `rg -i 'keyword' <tasks>`

Before you design anything, search `<tasks>` for the topic, closed tasks
included. The folder of a hit tells its status. For a hit in `closed/`,
read the `result` line of the header and Outcome first: the path does
not say whether the task was done or dropped. A closed task describes
the past: check it against the code before you rely on it.

A task in `doing/` is in work, maybe by another agent in another session.
If your work touches what it changes, read the task and tell the user
before you edit anything.

## Reading the unfinished tasks

Before you add a task, file a finding, or plan a task, read in full
every task in `new/`, `planning/`, `approved/`, `doing/`, and
`paused/`: a search by keyword misses a task written in other words. Do it in each session
that plans a task. To add a task or to file a finding, this reading and
the inbox are enough: do not search the tasks in `closed/`.

- Write in `refs` each of these tasks without which your task is
  misread, and name them in one line of the reply. When there is none,
  say nothing about links.
- When your task changes, or goes against, what a task in `approved/` or
  `doing/` builds, that task goes into `refs` too. Say so in its own
  line of the reply, with the reason. While you plan a task, tell the
  user at once about a decision that goes against any unfinished task.
  The user decides what to do with that task.
- Change another task only on the user's word. Propose a change only
  when that task, left as it is, becomes wrong or leads its agent to a
  mistake: a link back alone is no reason. The change is a short
  pointer: the number in `refs` and one line on what changes for that
  task. The decision itself stays in one task.

## Adding an idea or a bug

- Add only when the user asks.
- Read the unfinished tasks and the findings in `inbox/` first. If one
  covers the idea, add nothing: show its number and title, and ask
  whether to update it, to move the finding to `new/`, or to add a new
  task.
- Create the task with `plankit new` and write the title and the short
  paragraph. Do not add steps, an investigation, or a file list unless
  the user asks.
- Report the number and the title.

## Filing a finding

While doing other work you may see a real problem that you will not fix
now: a defect the current change did not cause, or a fix too large for the
current work. File it without asking, as a finding in the inbox, created
with `plankit new --inbox <slug>`. Never put what the user did not ask
for into `new/`.

- Say what is wrong, where in the code, and why it is not fixed now.
- Read the unfinished tasks, the findings in `inbox/`, and the rejected
  ideas first. Do not file what one of them covers.
- Do not file style remarks or anything you can fix in the current work.
- Name each finding in the chat when you file it, and again in your
  final report: `finding 23 in the inbox: title`.

The user reads the inbox when it suits them, and decides for each
finding: it moves to `new/`, it becomes a rejected idea, or it is
deleted. See "Status" and "Rejected ideas".

## First version first

By default, plan and build a feature fast and simply: a first version
that the user can try, without the small parts that are not critical.
Until the user has seen that version, nobody knows whether the feature
stays, changes, or is dropped, so early work on its small parts may be
wasted.

This is a value to judge by, not a checklist. For each question or part
that comes up, judge whether it is worth settling now.

- Ask the user only what they must decide now. Put off what can wait.
  When in doubt, put it off.
- Settle it now when the user needs it to judge the feature, or when
  skipping it can do harm that is hard to undo, such as a security hole
  or lost data.
- When settling it later would likely mean rebuilding much of the
  feature, that is a reason to think about it now, not a rule.
- Edge cases usually wait.
- A detail with an obvious answer is yours to decide. It is not a
  question for the user, and it is not put off.
- Write what is put off in the task's Later section.
- The user may ask for detail on anything. Then work that part out in
  detail. The rest stays as it is.

## Planning a task

- Move the task to `planning/`.
- Read the task and the unfinished tasks, then search `<tasks>` and the
  code for what it touches.
- Find out yourself what the code, the docs, or a run can tell you. Ask
  the user only what is theirs to decide.
- Think through the user's ideas with them. When you see a flaw
  or a better way, explain why. Record only what the user has
  clearly decided. When in doubt, keep discussing it.
- While it is unclear whether the task is worth doing, ask one short
  question with one short proposal, and show no design.
- Judge each question that comes up, as "First version first" says. Ask
  in chat, one at a time, a question that other questions depend on.
  Write the rest of what must be answered now into Open questions, and
  what can wait into Later.
- Write Decisions, Open questions, Later, and Steps into the same file.
- Write in Notes for agents each fact and each trap that the agent doing
  the work could easily miss.
- When one task covers several others, create a new task with
  `plankit new` and list their numbers in its first paragraph.
- After a review by the user or another agent, keep only the results.
- When you review a task, read Later. Tell the user when an item there is
  needed now.
- Before you ask for approval, cut the task to what the user must agree
  to.
- When the user approves, move the task to `approved/`. A task with open
  questions cannot be approved: name the ones that are left. Later does
  not block approval.
- The user approves only text they have read. When the message with the
  approval also changes the task's text, write the change and wait for a
  second approval.

## Asking questions

Open questions lets the user answer many questions in one message: "Q1
yes, Q4 disk, explain Q3".

```markdown
- Q3. Where is the cache kept?
  - Memory: fast, but lost on restart.
  - Disk: kept across restarts, but needs cleanup.
  - Proposed: disk. A restart must not lose an hour of work.
- Q4. Drop the old config format? Proposed: yes. No user has had it since
  version 2.
```

- While a task is planned, each proposal that the user must decide is a
  question, from your first reply on, even when you are sure of the
  answer.
- Give every question a label: `Q1`, `Q2`, and so on. It never changes.
  A new question takes the highest label so far, in the chat or the task,
  plus one: "Q2" must never name two questions.
- End every question with `Proposed:`, your answer, and its reason. When
  there is a real choice, list the options first.
- If the user says they do not understand a question, ask it again
  through one example from their project: what happens in it with
  each option.
- Move each part the user decides to Decisions, with its reason, unless
  "Task file" leaves it out. Move each part they put off to Later. In
  each case, remove the part from the question. Keep the rest open,
  including parts the user only asks you to explain or says they are
  unsure about.
- After you add or change questions, list the open ones in your reply,
  with their labels, in the language of the chat.

## Review of a task

The user may ask for a review: "review task 18", or "review task 18 with
Codex". Fresh agents review the task or the work done on it, and you
judge their findings.

`plankit skill show review` prints the rules of a review. Run it and read all
that it prints before you start, and follow it alone: never hand the
review to another skill, even when its description names a review or the
same agent.

## Carrying out a task

- Start only when the user asks. A task with Steps must be in `approved/`
  first. A small task in `new/` without Steps can be done directly.
- Move the task to `doing/` before the first edit. It stays there through
  every session, review, and fix.
- Read Notes for agents and Later before you start. Do not build what is in
  Later. When an item there turns out to be needed now, tell the user.
- Decide the details yourself: the task leaves them to you. Tick each step
  as soon as it is done.
- Write in Notes for agents what another agent needs to continue without
  the chat: what you found and what is left.
- In Outcome, list under "Decided without you" each choice the user could
  notice or dispute: behavior the task did not describe, a dependency, a
  limit. Leave out names and the order of edits. Show the list in your
  reply too.
- When the user changes the task during the work, write the change into
  Decisions and Steps and go on. Remove from Later an item that the work
  now includes.
- When you notice a new thing that can wait, add it to Later and go on.
- If the work must go against a decision, stop and ask the user. Write the
  answer into Decisions. Move the task to `planning/` only when it must be
  planned again. Putting off a part that the user agreed to goes against
  a decision.
- When the result is achieved and checked, write Outcome, leave the task
  in `doing/`, and tell the user that it waits for their word. Keep
  Outcome true while fixes go on.
- When the user calls the task done, close it:
  `plankit move 18 closed --result done`. For a
  task that covered others, close those too and name the covering task
  in their Outcome.

## Putting a task aside

When the user puts aside a task in `planning/`, move it to `new/` first.
The move commits the task with all its text, so the text stays in the
store's history. Then cut the task back to a note:

- Remove Decisions, Open questions, Later, and Steps.
- The text holds only the idea. When the user names thoughts to keep,
  write them there as ideas, not as decisions: they are discussed again
  when the task is planned again.
- Do not write why the planning stopped.
- In Notes for agents, keep the facts that the idea still needs, and remove
  the facts about the dropped decisions.

Leave the cut uncommitted: the user reads it as a diff.

## Pausing a task

A pause puts off a task in `new/` or `planning/` and keeps all its
text: Decisions, Open questions with their labels, Later, and Notes for
agents. Putting a task aside cuts it back to a note. When the user's word
fits both, ask which one they mean.

- When the user names a reason, write it in the `paused` field of the
  header first. Then move the task to `paused/`. The move commits the
  task at once with its uncommitted text, so no unread edit waits in a
  folded group.
- Change nothing else in a paused task, except on the user's word.
- When the user takes the task up again, move it to `planning/` or
  `new/`. Back in `planning/`, check its decisions against the code
  before you go on: the code may have changed during the pause. A move to
  `new/` cuts the task back to a note, as "Putting a task aside" says.
  When that move says the task was not committed, cut nothing: the cut
  would lose text the store's history does not have. Tell the user, and
  cut only after their "commit".

## Dropping a task

When the user decides not to do a task, write the reason in Outcome,
and close the task as dropped: `plankit move 18 closed --result dropped`.
Keep the rest of the body. Show the reason you wrote in your reply: the task is committed at once, so the user does
not read it in the store first.

## Deleting a task

A task that has lost its point, for example because a newer task
describes the same problem better, may be deleted instead of dropped. A
search no longer finds a deleted task: only the store's history keeps
its text. Delete only on the user's explicit word, such as "delete 17".

- `plankit delete 17` deletes a finding, or a task in `new/`,
  `planning/`, or `paused/`. It refuses a task in `approved/`,
  `doing/`, or `closed/`: tell the user, and drop nothing on your own.
- When the user names a reason, pass it in one line:
  `plankit delete 17 --reason "task 40 covers it"`. Never ask for a
  reason, and never invent one.
- The command commits the task's text first and then the deletion. The
  number is never given again.
- The command removes the number from the `refs` of every task outside
  `closed/` and names those tasks: name them in your reply. It commits
  each of them with the deletion, except one that had uncommitted
  changes: its new `refs` waits for the user's "commit".
- A closed task keeps the number in `refs`, and a text may still name
  it. For such a number, `plankit path 17` stops and says that the task
  was deleted, with the reason. Pass over the number, or read the task
  that the reason names.

## Rejected ideas

The store also keeps the project's rejected ideas: anything that the
project does not want, each with the reason. `plankit rejected path`
prints their file, which is missing while the project has none. A search
of `<tasks>` does not reach it. Read the whole file before you add a
task, file a finding, plan a task, design anything, or run a procedure.
They are private, as the tasks are.

- Do not propose, or file as a finding, what an entry covers.
- When the user asks for a task that an entry covers, name the entry and
  ask whether to add the task anyway.
- An entry may be stale or wrong. When you think that the right thing to
  do goes against one, tell the user, who changes it, removes it, or
  keeps it.

Before you write, change, or commit an entry, or turn a finding into
one, run `plankit skill show rejected` and read all that it prints.

## Procedures

The store also keeps procedures: private instructions for jobs that the
user runs many times. A procedure is not a task. Before you write,
change, run, or commit one, run `plankit skill show procedure` and read
all that it prints.
