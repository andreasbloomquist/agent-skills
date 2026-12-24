# agent-skills

Skills for [Claude Code](https://claude.com/claude-code) and [Codex](https://github.com/openai/codex), in the shared [Agent Skills](https://agentskills.io/specification) format — one `skills/<name>/SKILL.md` per skill, so the same tree loads in both runtimes.

Focus: building chat agents (LangGraph + AG-UI + React). The skills hold house conventions and the few library behaviours that are easy to get wrong. They don't restate what current models already know.

## Skills

| Skill | Use when | Checked against |
|---|---|---|
| `agent-tool-design` | Writing or reviewing a tool an LLM agent calls: what the model sees, what the UI gets, errors as data, untrusted upstream text | `langchain` 1.4.2 and 1.7.1 |
| `ag-ui-protocol` | Streaming a LangGraph agent to a browser over AG-UI, and the "event never arrived" traps | `ag-ui-langgraph` 0.0.45 and 0.2.0 |
| `chat-ui-patterns` | Building a streaming chat UI in React: live text, abort, tool status, scroll, live regions, IME | `@ag-ui/client` 1.0.0 and 1.0.7 |

`langgraph-patterns`, `agent-evals` and `principal-engineer-review` were retired in December 2026: Opus 5.6 and Sonnet 5.6 did as well without them. They are in the git history at `f81f30b`. If you still use Sonnet 4.6, the longer versions there suit it better, but they contain [known errors](evals/README.md#what-the-first-run-found).

## Using them

Clone and symlink into both runtimes; skills stay editable in place and load immediately (Claude Code agents load on the next session start):

```bash
git clone git@github.com:andreasbloomquist/agent-skills.git ~/agent-skills
~/agent-skills/link.sh
```

Or copy any `skills/<name>/` directory into `~/.claude/skills/` or `~/.codex/skills/`.

## Adding a skill

1. Write `skills/<name>/SKILL.md` (frontmatter: `name`, `description` starting "Use when…"). Heavy reference goes in a sibling `reference.md`.
2. Run `./link.sh` to symlink it into both runtimes.
3. Test it with [`evals/`](evals/README.md): run a realistic task without the skill first. If the model already passes, don't add the skill.

## Evals

[`evals/`](evals/README.md) checks what the skills claim against the installed packages and measures each skill with and without it, across models.

## License

MIT
