#!/usr/bin/env bash
# 啟動或接回專案主控 harness session（在 herdr pane 前景執行）。
# 本腳本不綁定特定 harness，須透過環境變數提供執行檔與對應參數：
#
# 必要環境變數：
#   CONTROLLER_CMD          主控 harness 執行指令（例如："my-harness"）
# 選用環境變數：
#   CONTROLLER_PROMPT_MODE  replace（預設，整份取代）或 append（附加至提示尾端）
#   CONTROLLER_PROMPT_FLAG  替換模式旗標（預設：--system-prompt）
#   CONTROLLER_APPEND_FLAG  附加模式旗標（預設：--append-system-prompt）
#   CONTROLLER_EXTRA_FLAGS  額外啟動參數（空白分隔，選填；例如關閉提示快照的旗標）
#
# 用法：
#   CONTROLLER_CMD="<指令>" bash scripts/herdr/start_controller.sh [額外參數…]
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "${root}"
prompt_file="${root}/hooks/controller-system-prompt.md"
mode="${CONTROLLER_PROMPT_MODE:-replace}"

if [ -z "${CONTROLLER_CMD:-}" ]; then
  echo "錯誤：未設定 CONTROLLER_CMD。請指定要啟動的主控 harness 指令。" >&2
  echo "範例：CONTROLLER_CMD=\"<harness 指令>\" bash scripts/herdr/start_controller.sh" >&2
  exit 2
fi

# 供啟動檢查勾點判斷是否由本腳本啟動（避免非提示檔改版情況下無限重啟）
export CONTROLLER_LAUNCH=1

extra=()
if [ -n "${CONTROLLER_EXTRA_FLAGS:-}" ]; then
  read -r -a extra <<< "${CONTROLLER_EXTRA_FLAGS}"
fi

case "${mode}" in
  replace)
    flag="${CONTROLLER_PROMPT_FLAG:---system-prompt}"
    ;;
  append)
    flag="${CONTROLLER_APPEND_FLAG:---append-system-prompt}"
    ;;
  *)
    echo "不支援的 CONTROLLER_PROMPT_MODE：${mode}（可選 replace 或 append）" >&2
    exit 2
    ;;
esac

read -r -a cmd <<< "${CONTROLLER_CMD}"
exec "${cmd[@]}" "${flag}" "$(cat "${prompt_file}")" "${extra[@]}" "$@"
