# Purpose

plankit makes it easy for a person and an AI agent to work things out
together. The agent does the hard part, and the person keeps control of
what matters to them. Every feature serves this.

## The problem

An agent can write more than a person can read with care. In a long chat
the person may miss important details and end up agreeing to everything.
When decisions and their reasons are lost, the next agent starts the same
discussion again.

## What plankit does

The agent writes down what matters in short texts that the person can
check and other agents can use:

- **Tasks**: a title, a short description, and a list of decisions. The
  person reads them and approves the task before the work starts, and
  later decides whether to accept the result. This is the idea that
  plankit began with.
- **Procedures**: the person explains a repeated job once, and every run
  follows the same short instruction.
- **Rules**: the person says once how agents must work in this project.
- **Rejected ideas**: what the project does not want, and why, so that
  nobody has to discuss it again.
- **Findings**: an agent writes down a problem it found, and the person
  decides later what to do with it.

The texts are private and stay outside the project's repository. Closed
tasks stay too, so an agent can find what was done before and why.

## Values

- **The agent does the hard part.** It studies the code, proposes ideas,
  finds weak points, and writes the text. From the person's rough
  thoughts it writes down what they mean, not their words.
- **Ask only what matters now.** The agent decides routine details
  itself, and names those of its choices that the person may want to
  change. It asks about what needs the person's judgment now. Other
  questions can wait: many are easier after trying a first version.
- **Make it easy to answer.** A question is in plain words, with an
  example when it helps, and with the agent's proposed answer and its
  reason. When there is a real choice, it shows the options. The person
  answers in a few words, or gives an idea of their own.
- **Make it easy to disagree.** Questioning one decision is as easy as
  agreeing to all of them.
- **Write to be understood in one reading.** The person gets the main
  point without the chat or the code. What only agents need stands apart.

## The balance

The person can lose control in two ways:

- The agent says and asks too much. The person is overloaded and agrees
  without reading.
- The agent says too little. It makes an important choice, and the person
  does not learn about it.

So keep the shortest wording that preserves the meaning. After one
reading, the person should understand what the text means for them and be
able to disagree with any part of it.
