# Skill evals

Do the skills in this repo still help? These evals measure that by running each task with and without the skill and checking the result with code.

| Part | Question | Cost |
|---|---|---|
| `claims/` | Is what the skills say true? Runs 47 of their statements against real packages. | free |
| `quiz.py` | Does the model already know it? What does it believe after reading the skill? | about $7 |
| `run.py closed` | One reply, no tools, skill text in the prompt. What does the text add to recall? | $0.05 to $0.40 a run |
| `run.py open` | A normal Claude Code session with the packages installed. The model chooses whether to load a skill. | $0.10 to $2 a run |
| `trigger.py` | Do the descriptions fire when they should, and only then? | about $3 |
| `proposed/` | Shorter, corrected drafts of three skills, tested as the `revised` arm. | |

## Setup

```bash
uv venv -p 3.13 /tmp/ev/py && uv pip install -p /tmp/ev/py/bin/python langgraph==1.2.11 langchain==1.4.2 langchain-core==1.6.3 langchain-anthropic==1.7.2 ag-ui-protocol==1.0.0 ag-ui-langgraph==0.0.45 fastapi httpx pytest pytest-asyncio
```

```bash
mkdir -p /tmp/ev/js && cd /tmp/ev/js && npm init -y && npm i @ag-ui/client@1.0.0 react@19 react-dom@19 typescript tsx jsdom @types/react @testing-library/react esbuild
```

```bash
export PY_ENV=/tmp/ev/py JS_ENV=/tmp/ev/js WORK=/tmp/ev/work && mkdir -p $WORK
```

## Run

```bash
$PY_ENV/bin/python claims/check_python.py && node claims/check_js.mjs $JS_ENV
```

```bash
python3 run.py closed --models claude-opus-5-6 claude-sonnet-5-6 --reps 3
```

```bash
python3 run.py open --tasks pe-review-hard:feature/payments-v2 --reps 2
```

```bash
python3 report.py
```

Finished runs are kept in `results/runs` and skipped next time; delete a file to repeat it. To test a changed skill, use `--conds revised --skills-root <dir>`. `run.py regrade` applies a changed grader to stored submissions without calling a model.

## When to rerun

- **You bump a pinned package:** run `claims/` against the new version. It is free and takes a minute.
- **A new model ships:** run `closed` for it. A skill whose `none` score is already 100% is a candidate for retirement.
- **You edit a skill:** run its tasks. The edit should not lower any score.

## Adding a task

Add `tasks/<name>/` with `task.json`, `prompt.md`, a grader that prints `{"checks": {...}, "notes": {...}}`, and `ref/` and `bad/` solutions. The grader must pass every check on `ref` and fail on `bad`. Put anything the grader requires in the prompt. If a check encodes a preference rather than correctness, name it `house_*` so it is scored separately.
