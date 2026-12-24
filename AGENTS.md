# AI Agent Start Guide

## Critical: Language and style
In chat, use the language the user writes in.
Do this even when the rules, code, and tool output are in English.

Write everything else in English only, even when the chat is in another language.
This includes code, comments, docs, commit messages, pull requests, issues,
and all other text for files or outside services.
Keep this text in English when you show it in chat.

Everything you write must be simple, short, and direct.
- Simple: Use common words and short sentences. Keep exact technical terms.
- Short: Write the shortest text that still gives the reader the facts and reasons they need.
- Direct: In chat, give the answer first. Do not answer follow-up questions the user has not asked.
  Unless asked, skip greetings, praise, and how you got the result.
  Do not repeat facts unless the reader needs them again.

## Mandatory Rules (external)
Read these files fully and follow them.
- `~/.agents/rules/general.md`
- `~/.agents/rules/code.md`
- `~/.agents/rules/python.md`

## Project Reading (context)
Read these before the first task; do not answer until you have.
- `README.md`
- `docs/purpose.md`
- `docs/architecture.md`
- `docs/integration.md`

## Testing
Test plankit only with `PLANKIT_DIR` set to a scratch folder, never on the real store, `~/.plankit`.
