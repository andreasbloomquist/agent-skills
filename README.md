# agent-skills

Skills for [Claude Code](https://claude.com/claude-code) and [Codex](https://github.com/openai/codex), in the shared [Agent Skills](https://agentskills.io/specification) format — one `skills/<name>/SKILL.md` per skill, so the same tree loads in both runtimes.

Focus: building chat agents (LangGraph + AG-UI + React). The skills hold house conventions and the few library behaviours that are easy to get wrong. They don't restate what current models already know.

## Skills

| Skill | Use when | Checked against |
|---|---|---|
| `agent-tool-design` | Writing or reviewing a tool an LLM agent calls: what the model sees, what the UI gets, errors as data, untrusted upstream text | `langchain` 1.4.2 and 1.7.1 |
| `ag-ui-protocol` | Streaming a LangGraph agent to a browser over AG-UI, and the "event never arrived" traps | `ag-ui-langgraph` 0.0.45 and 0.2.0 |
| `chat-ui-patterns` | Building a streaming chat UI in React: live text, abort, tool status, scroll, live regions, IME | `@ag-ui/client` 1.0.0 and 1.0.7 |

## What changed in December 2026, and why

These skills were written to fix mistakes that earlier models made with these libraries. We [tested them](evals/README.md) on five Claude models, with and without each skill. The older models needed them; the newest ones don't:

| Coding tasks | Without skills | With the old skills |
|---|---|---|
| Opus 5.6 and Sonnet 5.6, realistic sessions | 42 of 42 runs perfect | 41 of 42 runs perfect |
| Sonnet 4.6, one reply from memory | 46% of checks passed | 73% of checks passed |

The tests also found five wrong statements in the skills. So we retired three and cut the other three down to house conventions and library traps:

| Skill | Change | Why |
|---|---|---|
| `langgraph-patterns` | Retired | The 5.6 models scored 100% with and without it. It also said a working import doesn't exist. |
| `agent-evals` | Retired | The 5.6 models' tests caught every injected bug without it. It lowered both older models' scores. |
| `principal-engineer-review` and its agent | Retired | A plain review request found every planted defect. The skill found no more and cost 3 to 6 times as much. |
| `chat-ui-patterns` | Corrected, 65% shorter | Its example showed streamed text one token late, and Opus 5.5 and older copied that. It also left HTTP errors unhandled. |
| `ag-ui-protocol` | Corrected, 85% shorter | It said a tool's `artifact` never reaches the browser. It does, so private data there is exposed. Now also covers ag-ui-langgraph 0.2.0. |
| `agent-tool-design` | Corrected, 60% shorter | Same `artifact` error. The one skill that clearly changes what the 5.6 models write, because it holds our conventions. |

**After updating,** run `./link.sh` again. It removes the links to the retired skills.

**On Sonnet 4.6,** stay on the old versions, at commit `f81f30b`: it did much worse with the short ones. Watch for their [known errors](evals/README.md#errors-in-the-old-skills).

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
