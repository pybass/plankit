# Review of a plan

A part of the plankit skill. The skill itself, which `plankit skill show`
prints, holds the rules that this part relies on: the plan folder, the
commits, and the statuses.

You start fresh agents, the reviewers, wait for their findings, and judge
them. You do not review the plan or the work yourself.

The plan's status decides what is reviewed:

- `planning/`: the text of the plan.
- `doing/`: the work done on the plan.
- Any other status: say that there is nothing to review, and stop.

Before a review of the text, commit the plan if it has uncommitted
changes. Then the diff after the review shows only what the review
changed.

A review of the work commits nothing, in the store or in the project.
Before it:

- The plan must have an Outcome. Without one, say that the work is not
  finished, and stop.
- Find where the work is: the uncommitted changes of the project, the
  commits that Outcome lists, or both. The task names this, and lists no
  files. A plan number never stands in a commit, so a reviewer cannot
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
- It cannot write files. When the agent has no such mode, the task
  forbids it.
- It never stops to ask the user for an approval or an answer.
- It starts no other agent.

Two ways that meet them, checked from Claude Code:

- Claude, from Claude Code: the Agent tool with the `general-purpose`
  type. Set a model only when the reviewer would otherwise get a model
  other than yours. The `Explore` type reads only excerpts and the `fork`
  type inherits the chat, so neither fits.
- Codex: write the task to a temporary file outside the project, and run
  the command below from the project's folder. The answer is in the
  answer file. Remove both files after the review.

```
codex exec -c sandbox_mode=read-only -c approval_policy=never -o ANSWER_FILE - < TASK_FILE
```

Give every reviewer the same task. Fill in the paths, and put in the
part for the review you run.

```
You are a reviewer for one plan of the project in <project folder>.
Change no file, ask no questions, and start no other agent.

Read these in full, in this order:
1. The project's agent rules, such as AGENTS.md, and every file they
   tell you to read.
2. The plankit skill: run `plankit skill show` and read all that it
   prints. It speaks to the agent that writes the plans. You only
   review: use its rules for a plan.
3. The plan: <plan file>.
4. Each plan that the `refs` field of the plan's header names. The plans
   are in <plan folder>: plan 18 is `0018-*.md` in one of its folders.

<the part for this review>

Number the findings. Report the findings only: no summary, no praise,
and no list of what is correct.
```

The part for a review of the text:

```
Review the text of the plan. Check it against the code, the project's
rules, and the skill's rules for a plan. Report what is wrong, what is
missing, what in Later is needed now, and what can be cut or said in
simpler words. For each finding, name the place in the plan, the harm it
does if left as it is, and the proof: a place in the code, or a rule. Do
not ask for what the skill tells a plan to leave out.
```

The part for a review of the work:

```
Review the work done on the plan. The work is <the uncommitted changes
of the project, the commits with their ids, or both>. Read it with Git
commands that change nothing, and read the code around it. Run no tests
and no code of the project. The project may hold changes of other work:
skip what does not belong to the plan.

Check the work against the plan and the project's rules. Report where
the work does not do what the plan says, a defect in the changed code, a
broken rule of the project, and a choice that the user could notice or
dispute and that neither the plan nor its Outcome says. For each
finding, name the place in the work, the harm it does if left as it is,
and the proof: a place in the code or in the plan, or a rule.
```

When the reviewers have answered, merge the findings that say the same
thing. Reject a finding that has no proof or that does no harm. One
round: never send a reviewer a question or a second task.

After a review of the text:

- Reject a finding that a step already covers.
- Settle Work notes yourself: add, fix, or cut a note. A note never holds
  a decision.
- In the rest of the plan, edit yourself only where the meaning stays the
  same: a typo, a wrong name, simpler words, a cut of text that repeats.
- A change of meaning there is a proposal to the user. Make one only when
  you are sure the plan needs it before approval.

After a review of the work:

- Check each finding in the code before you act on it.
- Fix yourself what makes the work match the plan and the project's
  rules: a defect, a broken rule, a missed step, a wrong line in Outcome.
- Change only the work of this plan. When you are not sure whose code a
  finding is about, leave the code and tell the user.
- When the work made a choice that the user could notice or dispute, and
  neither the plan nor Outcome says it, remove nothing. Add the choice to
  "Decided without you". A choice that the project's rules let only the
  user make, such as a new dependency, is a proposal.
- A finding that changes a decision, or needs a choice that the plan did
  not make, is a proposal to the user. Make one only when you are sure
  the work needs it before the plan is called done.
- A finding that is true but can wait goes to the plan's Later.

The reply, in the language of the chat:

- One line: the reviewers that ran, and each one that failed.
- After a review of the work: two or three plain sentences on what you
  fixed, and each choice you added to "Decided without you".
- The proposals, with labels `P1`, `P2`, and so on. Tell each one in
  short sentences and common words, with no terms from the code: what
  happens now, what goes wrong, and what you propose.
- When there is no proposal, say that nothing needs a decision. List the
  edits, the fixes, and the rejected findings only when the user asks.

Act only on the proposals that the user accepts. A proposal without an
answer is dropped. It blocks neither the approval of the plan nor the
user's word that the plan is done.
