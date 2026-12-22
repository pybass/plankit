# Changelog

## Unreleased

- Rules: the user's own instructions for agents in a project, which win over its `AGENTS.md`. `plankit rules` prints them.
- Install the skill again: `plankit skill install <folder> --force`. Its description now tells an agent to run `plankit rules`.
- Codex needs one line in its settings to follow the rules: see the integration guide.
- The TUI has a clearer list: icons, colours, and cut titles, and `*` in place of `●` for uncommitted changes.

## 0.1.1 - 2026-12-21

- The TUI shows procedures and rejected ideas.
- `plankit delete` also deletes a task in `new/`, `planning/`, or `paused/`.
- Each decision of a task has a label: `D1`, `D2`, and so on.
- In a review, the agent settles a finding with one clearly right answer itself.
