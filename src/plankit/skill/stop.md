# Stopping the work on a task

A part of the plankit skill. The skill itself, which `plankit skill show`
prints, holds the rules that this part relies on: the task file, the
commits, and the statuses.

Each way needs the user's word: the task is put aside, paused, dropped, or
deleted.

## Putting a task aside

When the user puts aside a task in `planning/`, move it to `new/` first.
The move commits the task with all its text, so the text stays in the
store's history. Then cut the task back to a note:

- Remove Decisions, Open questions, Later, and Steps.
- The text holds only the idea. When the user names thoughts to keep,
  write them there as ideas, not as decisions: they are discussed again
  when the task is planned again.
- Do not write why the planning stopped.
- In Notes for agents, keep the facts that the idea still needs, and
  remove the facts about the dropped decisions.

Leave the cut uncommitted: the user reads it as a diff.

## Pausing a task

A pause puts off a task in `new/` or `planning/` and keeps all its text,
the open questions with their labels included. Putting a task aside cuts
it back to a note. When the user's word fits both, ask which one they
mean.

- Move the task to `paused/`. When the user names a reason, pass it in one
  line: `plankit move 18 paused --reason "waits for task 38"`. The move
  commits the task at once with its uncommitted text, so no unread edit
  waits in a folded group.
- Change nothing in a paused task, except on the user's word.
- When the user takes the task up again, move it to `planning/` or
  `new/`. In `planning/`, check its decisions against the code before you
  go on: the code may have changed during the pause. In `new/`, cut the
  task back to a note, as "Putting a task aside" says. When that move says
  the task was not committed, cut nothing: the cut would lose text the
  store's history does not have. Tell the user, and cut only after their
  "commit".

## Dropping a task

When the user decides not to do a task, write the reason in Outcome and
close the task: `plankit move 18 dropped`. Keep the rest of the body. Show
the reason you wrote in your reply: the task is committed at once, so the
user does not read it in the store first.

## Deleting a task

A task that has lost its point, for example because a newer task
describes the same problem better, may be deleted instead of dropped. A
search no longer finds it: only the store's history keeps its text.
Delete only on the user's explicit word, such as "delete 17".

- `plankit delete 17` deletes a finding, or a task in `new/`,
  `planning/`, or `paused/`. It refuses a task in another status: tell
  the user, and drop nothing on your own.
- When the user names a reason, pass it in one line:
  `plankit delete 17 --reason "task 40 covers it"`. Never ask for a
  reason, and never invent one.
- The command commits the task's text first and then the deletion. The
  number is never given again.
- The command removes the number from the `refs` of every task outside
  `closed/` and names those tasks: name them in your reply. It commits
  each of them with the deletion, except one that had uncommitted changes:
  its new `refs` waits for the user's "commit".
- A closed task keeps the number in `refs`, and a text may still name it.
  For such a number, `plankit path 17` stops and says that the task was
  deleted, with the reason. Pass over the number, or read the task that
  the reason names.
