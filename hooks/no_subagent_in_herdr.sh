#!/usr/bin/env bash
# pre-tool-use 勾點（委派工具）：herdr 環境中禁止內建 subagent／workflow，
# 派工一律在 herdr pane 開前景 harness TUI（docs/agents/herdr.md 第 3 節）。
# 例外：使用者明確指定用 subagent 時，輸入參數內含標記「[使用者指定subagent]」。
[ -z "${HERDR_PANE_ID:-}" ] && exit 0
input="$(cat)"
if printf '%s' "${input}" | grep -q '\[使用者指定subagent\]'; then
  exit 0
fi
cat <<'JSON'
{
  "hookSpecificOutput": {
    "hookEventName": "PreToolUse",
    "permissionDecision": "deny",
    "permissionDecisionReason": "herdr 環境中禁止使用內建 subagent／workflow：派工一律在 herdr pane 開前景 harness TUI（docs/agents/herdr.md 第 3 節）。只有使用者明確要求用 subagent 時，才在輸入加上「[使用者指定subagent]」標記；不得自行加標記繞過。"
  }
}
JSON
