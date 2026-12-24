# agent-skills

Skills for [Claude Code](https://claude.com/claude-code) and [Codex](https://github.com/openai/codex), in the shared [Agent Skills](https://agentskills.io/specification) format — one `skills/<name>/SKILL.md` per skill, so the same tree loads in both runtimes.

Focus: building modern chat agents (LangGraph + AG-UI + React) and reviewing code the way a principal engineer would. Every skill was written test-first — a baseline agent was run *without* the skill on a realistic task, its mistakes were checked against the installed package source, and the skill was written to fix exactly those, then re-verified.

## Skills

| Skill | Use when | Pinned to |
|---|---|---|
| `principal-engineer-review` | Reviewing a PR or branch diff before merge — dispatches five independent reviewers (maintainability, performance, security, regressions, over-engineering) and synthesizes one ranked report | — |
| `ag-ui-protocol` | Streaming a LangGraph agent to a browser over AG-UI — event catalog, adapter mapping, custom events, browser subscriber, and the "event never arrived" traps | `ag-ui-protocol` 1.0.0 · `ag-ui-langgraph` 0.0.45 · `@ag-ui/client` 1.0.0 |
| `langgraph-patterns` | Writing LangGraph / langchain 1.x agents — `create_agent`, middleware hooks, checkpointers, interrupts, streaming — and the silent-failure traps (e.g. `jump_to` without `@hook_config`) | `langgraph` 1.2.11 · `langchain` 1.4.2 · `langchain-core` 1.6.3 · `langchain-anthropic` 1.7.2 |
| `agent-tool-design` | Writing or reviewing a tool an LLM agent calls — two-channel results, errors as data, untrusted upstream text, record/replay | langchain 1.x example |
| `agent-evals` | Testing an agent deterministically — fake model, recorded tools, trajectory + payload assertions; judge layer delegated to `deepeval` | `langchain-core` 1.6.3 fake-model recipe |
| `chat-ui-patterns` | Building a streaming chat UI in React — buffers, abort, tool status, scroll anchoring, live regions, IME, reduced motion | `@ag-ui/client` 1.0.0 wiring |

`agents/` holds Claude Code subagent definitions the skills dispatch (`principal-engineer-reviewer`).

Reference skills are pinned to specific package versions on purpose: model recall of these APIs is stale, and the pinned identifiers were read from the installed source. If you bump a version, re-verify the skill against the new source before trusting it.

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
3. Test it: run an agent on a realistic task without the skill, record what it gets wrong, confirm the skill fixes it.

## Evals

[`evals/`](evals/README.md) checks what the skills claim against the installed packages and measures each skill with and without it, across models.

## License

MIT
