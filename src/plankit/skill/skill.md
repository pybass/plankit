The project's private plans live outside the project, in one store for all
projects: `~/.plankit/projects/<project>/`. A plan starts as a short note:
an idea, a bug, or an agent finding. It may grow into decisions and steps,
and it keeps the outcome. One Markdown file per plan, in a folder named
after its status. Nothing is ever deleted, so old decisions stay
searchable.

plankit is optional. The user may work with a plan or without one, and
both are normal. Do not push the user to write a plan.

The plans are private. Never copy their text or numbers into commits, pull
requests, code comments, or tracked files.

## The plan folder

Run `plankit path` from the project before anything else. It prints the
folder with this project's plans. Below, `<plans>` stands for that folder.
Never build the path yourself: in a Git worktree the folder name is not
the project's name.

If the command stops because the folder is missing, tell the user and
stop. Only the user decides between `plankit init` for a new project and
renaming the old folder after the project was renamed. Never create the
folder yourself.

## Committing changes

The store is a Git repository. A new or changed plan stays an
uncommitted change there, where the user finds it and reads it, until
the user decides. So commit a plan only on the user's word.
`plankit move` commits a change of status itself: see "Status". Commit
only in these two cases:

- The user says "commit". Commit the plans this session changed.
- The user asks for a review of a plan in `planning/`. The request is
  the user's word for a commit of that plan: commit it before the review
  starts. See "Review of a plan".

Leave every other change uncommitted: a new plan, the text you write
while a plan is worked out, and your edits during the work.

`plankit commit 18 -m "add steps"`

The command takes the numbers of the plans and commits only those plans,
edits the user made by hand included. The message says what changed, in a
few words; the command puts the plan numbers in front of it.

Several sessions may work on different plans of the project at the same
time. Pass only the numbers of plans that this session changed or that
the user's word names: a change in any other plan is not yours to commit.

When you change a plan other than the one under work, name it in the same
reply, so the user knows before saying "commit". After a commit, name the
committed plans.

To see which plans have uncommitted changes, run
`git -C <plans> status --short -uall .`. Run no Git command that writes
in the store.

## Plan file

`<plans>/<status>/NNNN-slug.md`

- `<status>` is one of six folders: `new`, `planning`, `approved`,
  `doing`, `done`, `cancelled`. The folder is the plan's status; the file
  has no status field. Never make any other folder.
- `NNNN` is the plan number, four digits. It is the plan's id: "plan 18" is
  `0018-*.md`. The user may also say "note 18".
- `slug` is three to six lowercase words that name the topic, joined by
  hyphens.
- Never rename the file. Move it only with `plankit move`.

Create every plan with `plankit new <slug>`, for example
`plankit new cache-lost-on-restart`. The command creates the file in
`new/` under the next free number and prints its path. The file holds the
header with today's date: write the tags, the title, and the text into
it. Never pick a number or create a plan file yourself: two sessions
could take the same number.

```markdown
---
created: 2026-12-03
tags: bug
refs: 15, 22
closed: 2026-12-05
---
# Title

What and why, in one to three sentences.

## Decisions
## Open questions
## Later
## Steps
## Outcome
## Work notes
```

The header has these four fields and no others. Only `created` is always
there: never write a field that has no value.

- `tags`: see "Tags".
- `refs`: the numbers of the other plans of this project without which
  this plan is misread, not every plan that the text names. Write them
  without leading zeros. Add a plan when you find one during the work on
  this plan, and keep it when it is done or cancelled. `refs` is
  information: it sets no order and forbids nothing. When a listed plan
  affects a decision of this plan, say how in the text.
- `closed`: the date the user said "done" or "cancel". `plankit move`
  writes and removes it: never do it yourself. Leave the date at the
  start of Outcome as it is: it says when the work ended.

Before you work a plan out, carry it out, or review it, read the plans in
its `refs`. When the plan needs something from a listed plan that does
not exist yet, tell the user. The user decides what to do first.

The first paragraph is the whole body of a fresh plan. Later it is the
summary: keep it true as the plan grows. The sections appear only when
needed, in this order.

- **Decisions**: what the work will do, as the user agreed it. Say what
  the user will see, not how the code does it. What the work will not do
  at all is a decision too.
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
  plan did not say and you chose.
- **Work notes**: for agents. Checked facts and traps, written from the
  first day of planning to the end of the work. No decisions and no
  reasoning. The user need not read it.

Write simple English, whatever language the user speaks. Keep only
established facts and decisions: no chat history, no record of a debate.
Never include secrets.

Write the plan for the user. They read all of it, and that is how they
control the work. Shorter is better: aim for one screen, about forty
lines above Work notes. Leave out what the agent doing the work can decide
alone, such as file names, function names, commands, and the order of
edits.

## Status

- `new/`: a note that nobody works on now. Who filed it and what it is
  about does not matter.
- `planning/`: the plan is being worked out, in one session or in several.
- `approved/`: the user approved the plan. Nobody has started the work.
- `doing/`: the work goes on, in one session or in many: building,
  review, fixes, changes the user asks for. The plan stays here until the
  user calls it done.
- `done/`: the user accepted the result. Outcome says what happened.
- `cancelled/`: the user decided not to do it. Outcome says why.

The user holds two gates: only the user approves a plan, and only the user
calls it done. Never move a plan to `done/` on your own, even when every
step is ticked.

To change the status, run `plankit move 18 approved`, never `mv`. The
command prints the plan's new path. After a move, use the new path. Never
write to the old one: that would make a second file with the same number.
A number lives in one folder only.

The command commits the plan itself and says whether it did: always on a
move to `approved`, `done`, or `cancelled`, and on `planning -> new`,
with the plan's uncommitted text, and on any other move only when the
plan has no uncommitted change.

Allowed moves, and who decides:

- `new -> planning`: the user asks to work the plan out, or to record a
  decision or a question in it.
- `planning -> approved`: only on the user's explicit approval, and only
  when no open question is left.
- `planning -> new`: only on the user's explicit word. See "Putting a
  plan aside".
- `approved -> doing`: you, when the user asks to carry the plan out and
  you start.
- `new -> doing`: you, when the user asks to do a small plan that has no
  Steps.
- `doing -> done`: only on the user's explicit word.
- `approved`, `doing -> planning`: the plan no longer holds and must be
  worked out again. Move it and tell the user.
- `new`, `planning`, `approved`, `doing -> cancelled`: only on the user's
  explicit word.
- `done -> doing`, `cancelled -> new`: only on the user's explicit word.
  Keep the old Outcome.

A plan in `new/` or `approved/` is not a request to work on it.

A plan in `new/` has no Decisions, Open questions, Later, or Steps. Move
it to `planning/` before you add any of them.

## Tags

Tags stand on one line of the header, separated by commas. They come
from a closed list: the tag `bug`, which comes with plankit, and the
user's tags. The user writes them in the `[tags]` table of the store's
`config.toml`, and they hold for all projects. A user's tag with the
name `bug` replaces the one of plankit.

Before you tag a plan, run `plankit tags`. It prints each tag with a
description that says when the tag fits.

- Add only the tags that `plankit tags` prints, and only when the
  description fits the plan.
- When no tag fits, add none. Do not propose a new tag: only the user
  adds a tag to the list.
- A tag that already stands in a plan and is not in the list stays.
  Leave it as it is.

## Finding plans

A search of the project does not reach the plans. Always give the folder.

- Plan 18: `plankit path 18`. Find a plan by its number only this way:
  the command stops when the number has no file, or more than one.
- Every plan, with its status in the path: `fd -e md . <plans>`
- New, with nobody at work on them: `fd -e md . <plans>/new`
- In work now: `fd -e md . <plans>/doing`
- Titles: `rg '^# ' <plans>`
- A tag: `rg '^tags:.*\bbug\b' <plans>`
- The plans that refer to plan 18: `rg '^refs:.*\b18\b' <plans>`
- A topic: `rg -i 'keyword' <plans>`

Before you design anything, search `<plans>` for the topic, finished and
cancelled plans included. The folder of a hit tells its status; read its
Outcome first. A plan in `done/` or `cancelled/` describes the past: check
it against the code before you rely on it.

A plan in `doing/` is in work, maybe by another agent in another session.
If your task touches what it changes, read the plan and tell the user
before you edit anything.

## Reading the unfinished plans

Before you add a plan, file a finding, or work a plan out, read in full
every plan in `new/`, `planning/`, `approved/`, and `doing/`: a search
by keyword misses a plan written in other words. Do it in each session
that works a plan out. To add a plan or file a finding, this reading is
enough: do not search the plans in `done/` and `cancelled/`.

- Write in `refs` each of these plans without which your plan is
  misread, and name them in one line of the reply. When there is none,
  say nothing about links.
- When your plan changes, or goes against, what a plan in `approved/` or
  `doing/` builds, that plan goes into `refs` too. Say so in its own
  line of the reply, with the reason. While you work a plan out, tell
  the user at once about a decision that goes against any unfinished
  plan. The user decides what to do with that plan.
- Change another plan only on the user's word. Propose a change only
  when that plan, left as it is, becomes wrong or leads its agent to a
  mistake: a link back alone is no reason. The change is a short
  pointer: the number in `refs` and one line on what changes for that
  plan. The decision itself stays in one plan.

## Adding an idea or a bug

- Add only when the user asks.
- Read the unfinished plans first. If one covers the idea, add nothing:
  show its number and title, and ask whether to update it or to add a
  new plan.
- Create the plan with `plankit new` and write the title and the short
  paragraph. Do not add steps, an investigation, or a file list unless
  the user asks.
- Report the number and the title.

## Filing a finding

While doing other work you may see a real problem that you will not fix
now: a defect the current change did not cause, or a fix too large for the
task. File it without asking, as a plan created with `plankit new`.

- Say what is wrong, where in the code, and why it is not fixed now.
- Read the unfinished plans first. Do not file what one of them covers.
- Do not file style remarks or anything you can fix inside the task.
- Name each filed plan in your final report: `filed plan 23: title`.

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
- Write what is put off in the plan's Later section.
- The user may ask for detail on anything. Then work that part out in
  detail. The rest stays as it is.

## Working a plan out

- Move the plan to `planning/`.
- Read the plan and the unfinished plans, then search `<plans>` and the
  code for what it touches.
- Find out yourself what the code, the docs, or a run can tell you. Ask
  the user only what is theirs to decide.
- Judge each question that comes up, as "First version first" says. Ask
  in chat, one at a time, a question that other questions depend on.
  Write the rest of what must be answered now into Open questions, and
  what can wait into Later.
- Write Decisions, Open questions, Later, and Steps into the same file.
- When a run or the code shows you a fact, write it in Work notes. Write
  there each trap the agent doing the work would walk into.
- When one plan covers several others, create a new plan with
  `plankit new` and list their numbers in its first paragraph.
- After a review by the user or another agent, keep only the results.
- When you review a plan, read Later. Tell the user when an item there is
  needed now.
- Before you ask for approval, cut the plan to what the user must agree
  to.
- When the user approves, move the plan to `approved/`. A plan with open
  questions cannot be approved: name the ones that are left. Later does
  not block approval.
- The user approves only text they have read. When the message with the
  approval also changes the plan's text, write the change and wait for a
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

- Give every question a label: `Q1`, `Q2`, and so on. A label does not
  change while its question is open. A new question takes the highest
  open label plus one.
- End every question with `Proposed:`, your answer, and its reason. When
  there is a real choice, list the options first.
- When the user answers, write the decision in Decisions and remove the
  question. When the user puts a question off, move it to Later.
- After you add or change questions, list the open ones in your reply,
  with their labels, in the language of the chat.

## Review of a plan

The user may ask for a review: "review plan 18", or "review plan 18 with
Codex". Fresh agents review the plan or the work done on it, and you
judge their findings.

`plankit skill show review` prints the procedure. Run it and read all
that it prints before you start, and follow it alone: never hand the
review to another skill, even when its description names a review or the
same agent.

## Carrying out a plan

- Start only when the user asks. A plan with Steps must be in `approved/`
  first. A small plan in `new/` without Steps can be done directly.
- Move the plan to `doing/` before the first edit. It stays there through
  every session, review, and fix.
- Read Work notes and Later before you start. Do not build what is in
  Later. When an item there turns out to be needed now, tell the user.
- Decide the details yourself: the plan leaves them to you. Tick each step
  as soon as it is done.
- Write in Work notes what another agent needs to continue without the
  chat: what you found, what you chose, and what is left.
- In Outcome, list under "Decided without you" each choice the user could
  notice or dispute: behavior the plan did not describe, a dependency, a
  limit. Leave out names and the order of edits. Show the list in your
  reply too.
- When the user changes the plan during the work, write the change into
  Decisions and Steps and go on. Remove from Later an item that the work
  now includes.
- When you notice a new thing that can wait, add it to Later and go on.
- If the work must go against a decision, stop and ask the user. Write the
  answer into Decisions. Move the plan to `planning/` only when it must be
  worked out again. Putting off a part that the user agreed to goes
  against a decision.
- When the result is achieved and checked, write Outcome, leave the plan
  in `doing/`, and tell the user that it waits for their word. Keep
  Outcome true while fixes go on.
- When the user calls the plan done, move the plan to `done/`. For a
  plan that covered others, close those too and name the covering plan
  in their Outcome.

## Putting a plan aside

When the user puts aside a plan in `planning/`, move it to `new/` first.
The move commits the plan with all its text, so the text stays in the
store's history. Then cut the plan back to a note:

- Remove Decisions, Open questions, Later, and Steps.
- The text holds only the idea. When the user names thoughts to keep,
  write them there as ideas, not as decisions: they are discussed again
  when the plan is worked out again.
- Do not write why the working-out stopped.
- In Work notes, keep the facts that the idea still needs, and remove
  the facts about the dropped decisions.

Leave the cut uncommitted: the user reads it as a diff.

## Cancelling a plan

When the user decides not to do a plan, write the reason in Outcome, and
move the plan to `cancelled/`. Keep the rest of the body. Show the reason
you wrote in your reply: the plan is committed at once, so the user does
not read it in the store first.
