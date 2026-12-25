#!/usr/bin/env bash
# stop_worker.sh — 通用 worker pane 收尾腳本（docs/agents/herdr.md 第 8 節）
#
# 用法：bash scripts/herdr/stop_worker.sh <pane> [--session <session_id>] [--timeout <秒>]
#
# 選用環境變數（給採用共享背景服務架構、退出 TUI 後回合仍可能續跑的 harness）：
#   WORKER_EXIT_TEXT       要送給 TUI 的退出指令（例如：/exit）；未設定則直接等待既有程序結束
#   WORKER_INTERRUPT_CMD   中斷背景回合的外部指令，執行時會附上 <pane> [session_id] 參數
#   WORKER_PROCESS_REGEX   判斷 worker TUI 是否仍存活的程序比對 regex（選填）
#
# 注意：絕不可殺掉承載多個 pane 的共享背景服務程序。
# 結束碼：0=STOP-OK  1=STOP-FAIL
set -o pipefail

PANE="${1:-}"
shift 2>/dev/null || true
SESSION_OPT=""
TIMEOUT=25
while [ $# -gt 0 ]; do
  case "$1" in
    --session) SESSION_OPT="${2:-}"; shift 2 ;;
    --timeout) TIMEOUT="${2:-25}"; shift 2 ;;
    *) shift ;;
  esac
done
[ -n "${PANE}" ] || { echo "用法：stop_worker.sh <pane> [--session <session_id>] [--timeout <秒>]"; exit 1; }
command -v herdr >/dev/null || { echo "STOP-FAIL 找不到 herdr"; exit 1; }

proc_info() { herdr pane process-info --pane "${PANE}" 2>/dev/null || true; }
tui_alive() {
  local info
  info="$(proc_info)"
  if [ -n "${WORKER_PROCESS_REGEX:-}" ]; then
    printf '%s\n' "${info}" | grep -E "${WORKER_PROCESS_REGEX}" >/dev/null
  else
    # 預設檢查是否仍有除 shell 以外的活著前景子程序
    printf '%s\n' "${info}" | grep -q '"has_foreground_process":true'
  fi
}

# 1) 若設定退出文字且 TUI 仍存活 → 清空輸入框後送出退出指令
if tui_alive && [ -n "${WORKER_EXIT_TEXT:-}" ]; then
  herdr pane send-keys "${PANE}" escape >/dev/null 2>&1 || true
  sleep 1
  herdr pane send-text "${PANE}" "${WORKER_EXIT_TEXT}" >/dev/null 2>&1 || true
  sleep 1
  herdr pane send-keys "${PANE}" enter >/dev/null 2>&1 || true

  ok=0
  for _ in $(seq 1 "${TIMEOUT}"); do
    sleep 1
    tui_alive || { ok=1; break; }
  done
  [ "${ok}" -eq 1 ] || { echo "STOP-FAIL worker 未在 ${TIMEOUT}s 內退出（pane ${PANE}）"; exit 1; }
fi

# 2) 若專案指定了背景回合中斷指令，則執行並確認回傳 0
if [ -n "${WORKER_INTERRUPT_CMD:-}" ]; then
  read -r -a icmd <<< "${WORKER_INTERRUPT_CMD}"
  if [ -n "${SESSION_OPT}" ]; then
    "${icmd[@]}" "${PANE}" "${SESSION_OPT}" || { echo "STOP-FAIL 中斷背景回合失敗（pane ${PANE} session ${SESSION_OPT}）"; exit 1; }
  else
    "${icmd[@]}" "${PANE}" || { echo "STOP-FAIL 中斷背景回合失敗（pane ${PANE}）"; exit 1; }
  fi
fi

# 3) 確認無殘留前景程序
if tui_alive; then
  echo "STOP-FAIL pane ${PANE} 仍有執行中的 worker 程序"
  exit 1
fi

echo "STOP-OK pane=${PANE}${SESSION_OPT:+ session=${SESSION_OPT}}"
exit 0
