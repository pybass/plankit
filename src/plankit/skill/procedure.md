# Procedures

A part of the plankit skill. The skill itself, which `plankit skill show`
prints, holds the rules that this part relies on: the store and the
commits.

A procedure is a private instruction for a job that the user runs many
times: a study of how other tools solve what the project solves, one
fixed kind of refactoring, a check that is repeated after each release.
A task does not fit such a job: it is written for one run and ends in
`closed/`.

A procedure is not a task, and the rules about a task do not hold for
it: it has no status, no steps, and no outcome. A task is carried out,
and a procedure is run. The numbers are apart too: procedure 3 and task
3 are two records.

The procedures are private. Never copy their text or numbers into
commits, pull requests, code comments, or tracked files. An instruction
that the project's repository may hold is a skill of the project, not a
procedure.

## The procedure folder

Run `plankit procedure path` from the project. It prints the folder with
this project's procedures. Below, `<procedures>` stands for that folder.
Never build the path yourself.

- Procedure 1: `plankit procedure path 1`. The command stops when the
  number has no file.
- Every procedure: `fd -e md . <procedures>`
- Titles: `rg '^# ' <procedures>`

## Procedure file

`<procedures>/NNNN-slug.md`

Create every procedure with `plankit procedure new <slug>`, for example
`plankit procedure new study-other-tools`. The command creates an empty
file under the next free number and prints its path. Never pick a number
or create the file yourself, and never rename the file.

```markdown
# Title

What the job is for, in one or two sentences.

The instruction: what to do in a run.

## Notes for agents (saved on the user's word, may be stale or wrong)
```

- The user reads the instruction, and controls every run through it. So
  keep it short, and put into it all that fits it.
- The notes hold the rest that is worth keeping from a run. Often it is
  an idea that the user does not want. The user may not read the notes.
  The section appears with the first note. Write its heading in full.

Write simple English, whatever language the user speaks. Never include
secrets.

## Writing a procedure

Write or change a procedure only when the user asks. Write a draft from
what the user said, and show it. The user asks for changes, in this
session or in a later one.

## Running a procedure

Run a procedure only when the user asks, as in "run procedure 1".

- Read the whole file before you start. Follow the instruction and the
  notes.
- Read the user's rules again and the project's rejected ideas, as the
  skill says: a procedure that looks for ideas would bring a rejected one
  again.
- A run leaves no record in the procedure. Its result is an edit in the
  project or a task, each under its usual rules.
- Change the instruction only when the user agrees: propose the change,
  and write it after their word.
- A note may be wrong, as the user can be. When you think one is, say so
  and ask. Change or remove the note only after the answer.

## Writing a note

- Write a note when the user says so, as in "we do not want this, save
  it to the notes". Keep the reason with it when the user gave one, and
  never invent one.
- "Save it to rejected" is no note: it makes a rejected idea of the
  project. See `plankit skill show rejected`.
- A bare "no" may mean "not now". It is no note, and you do not ask about
  it.
- At the end of the run, propose your own notes once, in one list. Write
  the ones that the user accepts.

## Committing

A new or changed procedure stays an uncommitted change in the store
until the user says "commit". So does a note from a run. Name each
procedure you changed in the reply. On "commit", commit the procedures
that this session changed, together with its tasks:

`plankit procedure commit 1 -m "add a note"`

The command takes the numbers of the procedures and commits only those.
After a commit, name the committed procedures.
