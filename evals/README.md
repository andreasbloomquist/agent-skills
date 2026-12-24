# Skill evals

Do the skills in this repo still help? These evals measure that by running each task with and without the skill and checking the result with code.

| Part | Question | Cost |
|---|---|---|
| `claims/` | Is what the skills say true? Runs their checkable statements against real packages. | free |
| `quiz.py` | Does the model already know it? What does it believe after reading the skill? | about $7 |
| `run.py closed` | One reply, no tools, skill text in the prompt. What does the text add to recall? | $0.05 to $0.40 a run |
| `run.py open` | A normal Claude Code session with the packages installed. The model chooses whether to load a skill. | $0.10 to $2 a run |
| `trigger.py` | Do the descriptions fire when they should, and only then? | about $3 |

## Setup

```bash
uv venv -p 3.13 /tmp/ev/py && uv pip install -p /tmp/ev/py/bin/python langgraph==1.2.11 langchain==1.4.2 langchain-core==1.6.3 langchain-anthropic==1.7.2 ag-ui-protocol==1.0.0 ag-ui-langgraph==0.0.45 fastapi httpx pytest pytest-asyncio
```

```bash
mkdir -p /tmp/ev/js && (cd /tmp/ev/js && npm init -y && npm i @ag-ui/client@1.0.0 react@19 react-dom@19 typescript tsx jsdom @types/react @testing-library/react esbuild)
```

```bash
export PY_ENV=/tmp/ev/py JS_ENV=/tmp/ev/js WORK=/tmp/ev/work && mkdir -p $WORK
```

## Run

Run these from `evals/`. The ones that call a model cost money.

```bash
$PY_ENV/bin/python claims/check_python.py && node claims/check_js.mjs $JS_ENV
```

```bash
python3 run.py closed --tasks agui-server tool-design chat-store chat-component --reps 3 --out /tmp/ev/out
```

```bash
python3 run.py open --conds none --tasks pe-review-hard:feature/payments-v2 --reps 2 --out /tmp/ev/out
```

```bash
python3 report.py
```

Finished runs in the `--out` folder are skipped, so use a new folder to repeat them. `report.py` rebuilds the published tables from `results/`. To test a draft without changing `skills/`, use `--conds revised --skills-root <dir>`. `run.py regrade` applies a changed grader to stored submissions without calling a model.

## Results, December 2026

432 benchmark runs on five models, about $164 at API list prices, on the skills as they were at `f81f30b`. [The main README](../README.md#what-changed-in-december-2026-and-why) says what we changed as a result. For the charts and full tables, open `results/report.html`; the numbers are in `results/summary.json`.

Share of checks passed from memory (`closed`), averaged over seven coding tasks:

| Model | No skill | Old skill |
|---|---|---|
| Opus 5.6 | 100% | 100% |
| Sonnet 5.6 | 100% | 100% |
| Opus 5.5 | 99% | 99% |
| Opus 4.8 | 88% | 86% |
| Sonnet 4.6 | 46% | 73% |

- **Realistic sessions (`open`):** Opus 5.6 and Sonnet 5.6 had 42 of 42 perfect runs without skills and 41 of 42 with them.
- **Shorter skills:** the first draft (`revised`) matched or beat the old skills on every model except Sonnet 4.6, which relied on the long worked examples. The final text had 24 of 24 perfect runs in realistic sessions on Opus 5.6 and Sonnet 5.6, and followed our tool conventions in all of them.
- **Triggering:** the old descriptions fired on 72 of 72 relevant prompts and on none of 36 near misses. The new ones were right on 48 of 48.

### Errors in the old skills

- `textMessageBuffer` does not include the current delta, so rendering it alone lags by one token.
- `runAgent()` rejects on an HTTP error, so it must be caught.
- `ToolMessage.artifact` does reach the browser.
- A missing `messages` key in the graph state doesn't fail the request; the user's message is silently dropped.
- `MemorySaver` exists, as an alias of `InMemorySaver`.
- `create_agent` sets the recursion limit to 9,999, not 25.

### Limits

- The 5.6 models score near 100% without help, so these tasks can't rule out a benefit on much larger jobs.
- There are three runs per cell, and one or two for reviews. Treat small differences as noise.
- "No skill" means none of this repo's skills. Claude Code's built-in ones stay available.
- The review skill sends work to subagents on other models, so its results on older models are not a fair comparison. `summary.json` lists such runs under `mixed_models`.
- Some `tool-design` checks go beyond the prompt, such as telling a temporary failure from a permanent one.
- Everything ran in Claude Code at medium effort. Codex was not tested.

### Rerunning the old skills

In `results/runs`, `skill` is the old text and `revised` is the first shorter draft. `results/final` and `results/final-trigger` test the text now in `skills/`. Each result records a hash of the skill text it used, and a run refuses to resume over results from a different text.

To test a retired skill again, check out `f81f30b` elsewhere and pass its `skills` directory as `--skills-root` with `--conds revised`. Tasks for retired skills still run with `--conds none`, which is useful for new models.

## When to rerun

- **You bump a pinned package:** run `claims/` against the new version. It is free and takes a minute.
- **A new model ships:** add `--models <id>` to the `closed` command above. A skill whose `none` score is already 100% is a candidate for retirement.
- **You edit a skill:** run its tasks with a new `--out`, and `trigger.py --out <new folder>` if you changed its description. The edit should not lower any score.

## Adding a task

Add `tasks/<name>/` with `task.json`, `prompt.md`, a grader that prints `{"checks": {...}, "notes": {...}}`, and `ref/` and `bad/` solutions. The grader must pass every check on `ref` and fail on `bad`. Put anything the grader requires in the prompt. If a check encodes a preference rather than correctness, name it `house_*` so it is scored separately.
