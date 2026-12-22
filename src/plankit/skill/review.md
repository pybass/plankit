# Review of a task

A part of the plankit skill. The skill itself, which `plankit skill show`
prints, holds the rules that this part relies on: the task folder, the
commits, and the statuses.

You start fresh agents, the reviewers, wait for their findings, and judge
them. You do not review the task or the work yourself.

Below, "the project's rules" are its agent rules, such as `AGENTS.md`,
together with the user's rules that `plankit rules` prints. The user's
rules win: work that follows one of them against `AGENTS.md` is right.

The task's status decides what is reviewed:

- `planning/`: the text of the task.
- `doing/`: the work done on the task.
- Any other status: say that there is nothing to review, and stop.

Before a review of the text, commit the task if it has uncommitted
changes. Then the diff after the review shows only what the review
changed.

A review of the work commits nothing, in the store or in the project.
Before it:

- The task must have an Outcome. Without one, say that the work is not
  finished, and stop.
- Find where the work is: the uncommitted changes of the project, the
  commits that Outcome lists, or both. The prompt names this, and lists
  no files. A task number never stands in a commit, so a reviewer cannot
  find the commits itself.

The reviewers:

- When the request says who reviews, exactly those agents review, and no
  others: "with Codex" is Codex alone, and "with Claude and Codex" is
  both. You are not a reviewer, so naming another agent does not add one
  of your own kind.
- Otherwise run `plankit config`. The agents of `review.default_agents`
  review, except each one that the request leaves out, as in "without
  Codex". If the command fails, show the user its error and stop.
- When this leaves no agent, one agent of your own kind reviews.
- Never start an agent of another kind that neither the request nor the
  setting names: it may spend the user's money or usage limit.
- A reviewer of your own kind gets your model. Give it the effort that
  the user names in the request. When the user names none, set none.
- Start all the reviewers before you wait for any, so that they run at
  the same time. A review may take several minutes: run a reviewer that
  is a shell command in the background.
- When a reviewer fails or gives no answer, go on with the others. When
  none answers, say so and stop.

Whatever way you start a reviewer, it must meet these requirements:

- It is a new session that gets nothing from the chat.
- It cannot write files. When the agent has no such mode, the prompt
  forbids it.
- It never stops to ask the user for an approval or an answer.
- It starts no other agent.

Two ways that meet them, checked from Claude Code:

- Claude, from Claude Code: the Agent tool with the `general-purpose`
  type. Set a model only when the reviewer would otherwise get a model
  other than yours. The `Explore` type reads only excerpts and the `fork`
  type inherits the chat, so neither fits.
- Codex: write the prompt to a temporary file outside the project, and
  run the command below from the project's folder. The answer is in the
  answer file. Remove both files after the review.

```
codex exec -c sandbox_mode=read-only -c approval_policy=never -o ANSWER_FILE - < PROMPT_FILE
```

Give every reviewer the same prompt. Fill in the paths, and put in the
part for the review you run.

```
You are a reviewer for one task of the project in <project folder>.
Change no file, ask no questions, and start no other agent.

Read these in full, in this order:
1. The project's agent rules, such as AGENTS.md, and every file they
   tell you to read.
2. The user's rules: run `plankit rules` in the project folder. It may
   print nothing. The user's rules win over the project's agent rules:
   where the two differ, work that follows the user's rule is no finding.
   Below, "the project's rules" are both together.
3. The plankit skill: run `plankit skill show` and read all that it
   prints. It speaks to the agent that writes the tasks. You only
   review: use its rules for a task.
4. The task: <task file>.
5. Each task that the `refs` field of the task's header names. The tasks
   are in <task folder>: task 18 is `0018-*.md` in one of its folders.

<the part for this review>

For each decision of the task that has a reason, think whether the reason
is true and whether it really supports the decision. Report an error in
it, also when it does no harm now, and say whether the decision still
holds. Name the decision as the place. The proof that a reason is false
is a place in the code, in the docs, or in the task. The proof that it
does not support the decision is your argument. A missing reason is no
finding.

Number the findings. Report the findings only: no summary, no praise,
and no list of what is correct.
```

The part for a review of the text:

```
Review the text of the task. Check it against the code, the project's
rules, and the skill's rules for a task. Report what is wrong, what is
missing, what in Later is needed now, and what can be cut or said in
simpler words. For each finding, name the place in the task, the harm it
does if left as it is, and the proof: a place in the code, or a rule. Do
not ask for what the skill tells a task to leave out.

For the title, the first paragraph, and each decision, do not report
extra words as such a finding. When one of them can be said shorter with
nothing lost, give the whole shorter wording. It keeps every reason,
condition, and exception, and it needs no harm and no proof.
```

The part for a review of the work:

```
Review the work done on the task. The work is <the uncommitted changes
of the project, the commits with their ids, or both>. Read it with Git
commands that change nothing, and read the code around it. Run no tests
and no code of the project. The project may hold changes of other work:
skip what does not belong to the task.

Check the work against the task and the project's rules. Report where
the work does not do what the task says, a defect in the changed code, a
broken rule of the project, and a choice that the user could notice or
dispute and that neither the task nor its Outcome says. A choice that
only the task's Notes for agents name is not said. For each
finding, name the place in the work, the harm it does if left as it is,
and the proof: a place in the code or in the task, or a rule.
```

When the reviewers have answered, merge the findings that say the same
thing. Reject a finding that has no proof or that does no harm, except a
shorter wording of the title, the first paragraph, or a decision in a
review of the text. One round: never send a reviewer a question or a
second prompt.

A finding about the reason of a decision has its own rule, in both
reviews, and the other rules for findings do not apply to it. Check it
yourself, in the code or by its argument. When the error is real,
ask whether a true reason still supports the decision. When one does,
write it into the task yourself, in place of the wrong one, and do not
ask the user. When none does, make it a proposal: without a reason, the
decision or the whole task may be pointless. Then change neither the
decision nor its reason before the user answers.

After a review of the text:

- Reject a finding that a step already covers.
- Settle Notes for agents yourself: add, fix, or cut a note. A note
  never holds a decision.
- In the rest of the task, edit yourself only where the meaning stays the
  same: a typo, a wrong name, simpler words, a cut of text that repeats.
- Drop a change of meaning there that changes nothing that will be
  built.
- When it changes what will be built and one answer is clearly right,
  write it into the task yourself: the user reads the task before the
  approval. It is a proposal to the user only when there is a real
  choice, where each answer has a cost, or when the answer goes against
  a decision of the task.
- Write a shorter wording of the title, the first paragraph, or a
  decision into the task yourself, without a question to the user, when
  you are sure that it loses nothing: no knowledge, idea, or meaning,
  and no reason, condition, or exception. When you are not sure, keep
  the task's wording. Of two wordings for one text, take the shorter one
  that loses nothing. A decision whose reason is a proposal stays as
  it is until the user answers.

After a review of the work:

- Check each finding in the code before you act on it.
- Fix yourself what makes the work match the task and the project's
  rules: a defect, a broken rule, a missed step, a wrong line in Outcome.
- Change only the work of this task. When you are not sure whose code a
  finding is about, leave the code and tell the user.
- When the work made a choice that the user could notice or dispute, and
  neither the task nor Outcome says it, remove nothing. A choice that
  only Notes for agents name is not said. Add the choice to
  "Decided without you". A choice that the project's rules let only the
  user make, such as a new dependency, is a proposal.
- A finding that needs a choice that the task did not make is yours when
  one answer is clearly right: make the choice, and add it to "Decided
  without you".
- A finding that changes a decision, or needs a choice where each answer
  has a cost, is a proposal to the user. Make one only when you are sure
  the work needs it before the task is called done.
- A finding that is true but can wait goes to the task's Later.

The reply, in the language of the chat:

- One line: the reviewers that ran, and each one that failed.
- After a review of the text: one line for each change of meaning that
  you wrote into the task yourself.
- After a review of the work: two or three plain sentences on what you
  fixed, and each choice you added to "Decided without you".
- The proposals, with labels `P1`, `P2`, and so on. Tell each one in
  short sentences and common words, with no terms from the code: what
  happens now, what goes wrong, and what you propose.
- When there is no proposal, say that nothing needs a decision. List the
  edits, the fixes, and the rejected findings only when the user asks.

Act only on the proposals that the user accepts. A proposal without an
answer is dropped. It blocks neither the approval of the task nor the
user's word that the task is done.
