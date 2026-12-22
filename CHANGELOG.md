# Changelog

## 0.2.0 - 2026-12-22

- Rules: your own instructions for agents in a project, which win over its `AGENTS.md`.
- To use rules, install the skill again: `plankit skill install <folder> --force`. Codex also needs one line in its settings: see the integration guide.
- An agent renames a task's file when its topic changes, with `plankit rename`.
- The TUI list has icons and colours, and `*` in place of `●` marks uncommitted changes.

## 0.1.1 - 2026-12-21

- The TUI shows procedures and rejected ideas.
- `plankit delete` also deletes a task in `new/`, `planning/`, or `paused/`.
- Each decision of a task has a label: `D1`, `D2`, and so on.
- In a review, the agent settles a finding with one clearly right answer itself.
