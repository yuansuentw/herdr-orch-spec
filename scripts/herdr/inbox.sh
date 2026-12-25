#!/usr/bin/env bash
# 收件檔：agent 之間往上的回報寫進「收件人」自己的收件檔，收件人以背景監看工具盯檔接收通知，
# 不經過 herdr 打字進對方輸入框（避免插進使用者的輸入）。規範見 docs/agents/herdr.md 第 2 節。
#
# 用法：
#   bash scripts/herdr/inbox.sh send  <收件人> <來源> "<內容>"
#   bash scripts/herdr/inbox.sh watch <收件人>
#   bash scripts/herdr/inbox.sh path  <收件人>
# 收件人限英數與 ._-（主控固定 controller）。預設目錄 scripts/herdr/inbox/，可用 AGENT_INBOX_DIR 覆蓋。
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DIR="${AGENT_INBOX_DIR:-${SCRIPT_DIR}/inbox}"
cmd="${1:-}"
to="${2:-}"
if [[ ! "${to}" =~ ^[A-Za-z0-9._-]+$ ]]; then
  echo "用法：inbox.sh send|watch|path <收件人> ...（收件人只能用英數與 ._-）" >&2
  exit 2
fi
f="${DIR}/${to}.log"
seen="${DIR}/.${to}.seen"
case "${cmd}" in
  send)
    from="${3:-}"
    msg="${4:-}"
    [ -n "${from}" ] && [ -n "${msg}" ] || { echo "用法：inbox.sh send <收件人> <來源> \"<內容>\"" >&2; exit 2; }
    mkdir -p "${DIR}"
    msg="${msg//$'\r'/ }"
    msg="${msg//$'\n'/ }"
    printf '%s [herdr:%s] %s\n' "$(date '+%m-%d %H:%M:%S')" "${from}" "${msg}" >> "${f}"
    echo "INBOX-SENT ${to}"
    ;;
  watch)
    mkdir -p "${DIR}"
    touch "${f}"
    if [ -f "${seen}" ]; then
      n="$(cat "${seen}")"
    else
      n="$(wc -l < "${f}" | tr -d ' ')"
      echo "${n}" >| "${seen}"
    fi
    while :; do
      t="$(wc -l < "${f}" | tr -d ' ')"
      if [ "${t}" -lt "${n}" ]; then
        n=0
      fi
      if [ "${t}" -gt "${n}" ]; then
        sed -n "$((n + 1)),${t}p" "${f}"
        n="${t}"
        echo "${n}" >| "${seen}"
      fi
      sleep 2
    done
    ;;
  path)
    echo "${f}"
    ;;
  *)
    echo "用法：inbox.sh send|watch|path <收件人> ..." >&2
    exit 2
    ;;
esac
