#!/usr/bin/env bash
# Symlink every skill into Claude Code and Codex, and every agent into Claude Code.
# Idempotent. Never overwrites a real directory or file that is already there.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CLAUDE_SKILLS="${CLAUDE_HOME:-$HOME/.claude}/skills"
CLAUDE_AGENTS="${CLAUDE_HOME:-$HOME/.claude}/agents"
CODEX_SKILLS="${CODEX_HOME:-$HOME/.codex}/skills"

link() {
  local src="$1" dst="$2"
  if [ -L "$dst" ]; then
    ln -sfn "$src" "$dst"; echo "relinked  $dst"
  elif [ -e "$dst" ]; then
    echo "skipped   $dst (exists and is not a symlink)"
  else
    ln -s "$src" "$dst"; echo "linked    $dst"
  fi
}

# Is this link target inside this repo, however its path is spelled?
ours() {
  local parent
  [[ "$1" == "$REPO"/* ]] && return 0
  parent="$(cd "$(dirname "$1")" 2>/dev/null && pwd -P)" || return 1
  [[ "$parent" == "$(cd "$REPO" && pwd -P)"/* ]]
}

mkdir -p "$CLAUDE_SKILLS" "$CLAUDE_AGENTS" "$CODEX_SKILLS"

for d in "$REPO"/skills/*/; do
  [ -f "$d/SKILL.md" ] || continue   # git leaves a retired skill's folder behind if it holds ignored files
  n="$(basename "$d")"
  link "$REPO/skills/$n" "$CLAUDE_SKILLS/$n"
  link "$REPO/skills/$n" "$CODEX_SKILLS/$n"
done

for f in "$REPO"/agents/*.md; do
  [ -e "$f" ] || continue
  link "$f" "$CLAUDE_AGENTS/$(basename "$f")"
done

# Remove links to skills and agents that this repo no longer has.
for l in "$CLAUDE_SKILLS"/* "$CODEX_SKILLS"/* "$CLAUDE_AGENTS"/*; do
  if [ -L "$l" ] && ours "$(readlink "$l")" && [ ! -f "$l" ] && [ ! -f "$l/SKILL.md" ]; then
    rm "$l"; echo "removed   $l (no longer in this repo)"
  fi
done

echo "Done. Skills load immediately; Claude Code agents load on the next session start."
