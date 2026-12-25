#!/usr/bin/env bash
# 在 herdr pane 持續顯示一個 Markdown 檔：檔案修改時間或 pane 大小改變就重繪（看板、回覆、決策面板用）。
# 用法：bash scripts/herdr/md_view.sh <檔案> [間隔秒數] [--scroll]
# 取 mtime 先用 GNU（Linux/WSL）stat -c %Y，再退回 BSD（macOS）stat -f %m（避免 GNU stat -f 輸出一直變）。
f="${1:?用法：md_view.sh <檔案> [間隔秒數] [--scroll]}"
interval="${2:-2}"
scroll=0
if [ "${2:-}" = "--scroll" ]; then
  interval=2
  scroll=1
elif [ "${3:-}" = "--scroll" ]; then
  scroll=1
fi
last=""

mtime() { stat -c %Y "${f}" 2>/dev/null || stat -f %m "${f}" 2>/dev/null; }
show() {
  local b
  b="$(command -v bat || command -v batcat || true)"
  if [ -n "${b}" ]; then
    "${b}" --paging=never --style=plain --color=always --wrap=character --terminal-width="${cols}" -l md "${f}"
  else
    fold -w "${cols}" "${f}"
  fi
}

if [ "${scroll}" = "1" ]; then
  trap 'printf "\033[?1000l\033[?1006l\033[?25h\033[?1049l"' EXIT
  trap 'exit' INT TERM HUP
  printf '\033[?1049h\033[?25l\033[?1000h\033[?1006h'
  top=0; old_content=""; old_size=""; redraw=1
  while :; do
    read -r rows cols < <(stty size </dev/tty 2>/dev/null || echo "24 80")
    size="${rows} ${cols}"
    content="$(cksum 2>/dev/null < "${f}" || printf missing)"
    if [ "${content}" != "${old_content}" ] || [ "${size}" != "${old_size}" ]; then
      [ "${content}" = "${old_content}" ] || top=0
      lines=()
      while IFS= read -r line || [ -n "${line}" ]; do lines[${#lines[@]}]="${line}"; done < <(
        if [ "${content}" = missing ]; then printf '（等待 %s 建立）\n' "${f}"; else show; fi
      )
      old_content="${content}"; old_size="${size}"; redraw=1
    fi
    page=$((rows - 1)); [ "${page}" -gt 0 ] || page=1
    max=$((${#lines[@]} - page)); [ "${max}" -ge 0 ] || max=0
    [ "${top}" -le "${max}" ] || top="${max}"
    if [ "${redraw}" = "1" ]; then
      printf '\033[H'
      i=0
      while [ "${i}" -lt "${page}" ]; do
        index=$((top + i))
        printf '%s\033[K\r\n' "${lines[${index}]:-}"
        i=$((i + 1))
      done
      printf '\033[K%d/%d  ↑↓ PgUp/PgDn 空白 g/G q' "$((top + 1))" "${#lines[@]}"
      redraw=0
    fi
    key=""
    IFS= read -rsn1 -t "${interval}" key </dev/tty || :
    case "${key}" in
      $'\033')
        seq=""; IFS= read -rsn1 -t 0.05 seq </dev/tty || :
        if [ "${seq}" = '[' ]; then
          IFS= read -rsn1 -t 0.05 seq </dev/tty || :
          case "${seq}" in
            A) top=$((top - 1)); redraw=1 ;;
            B) top=$((top + 1)); redraw=1 ;;
            5|6)
              IFS= read -rsn1 -t 0.05 _ignored </dev/tty || :
              if [ "${seq}" = 5 ]; then top=$((top - page)); else top=$((top + page)); fi
              redraw=1
              ;;
            '<')
              mouse=""; char=""
              while IFS= read -rsn1 -t 0.05 char </dev/tty; do
                case "${char}" in M|m) break ;; *) mouse="${mouse}${char}" ;; esac
              done
              case "${mouse%%;*}" in 64) top=$((top - 3)); redraw=1 ;; 65) top=$((top + 3)); redraw=1 ;; esac
              ;;
          esac
        fi
        ;;
      j) top=$((top + 1)); redraw=1 ;;
      k) top=$((top - 1)); redraw=1 ;;
      ' ') top=$((top + page)); redraw=1 ;;
      b) top=$((top - page)); redraw=1 ;;
      g) top=0; redraw=1 ;;
      G) top="${max}"; redraw=1 ;;
      q) exit ;;
    esac
    [ "${top}" -ge 0 ] || top=0
  done
fi

clear
while :; do
  read -r rows cols < <(stty size </dev/tty 2>/dev/null || echo "24 80")
  now="$(mtime)"
  key="${now} ${rows} ${cols}"
  if [ "${key}" != "${last}" ]; then
    out="$(if [ -n "${now}" ]; then show; else echo "（等待 ${f} 建立）"; fi | head -n $((rows - 1)) | sed $'s/$/\033[K/')"
    printf '\033[3J\033[H%s\033[J' "${out}"
    last="${key}"
  fi
  sleep "${interval}"
done
