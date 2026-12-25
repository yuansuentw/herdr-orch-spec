#!/usr/bin/env python3
"""turn-stop 勾點（選用）：回合結束時檢查主控的回覆面板與看板（docs/agents/controller-conduct.md 第 6 節）。

只對主控 session 且看板檔存在時生效。依序檢查，命中第一項擋一次：
1. 看板沒有「## 使用者交代」區或該區為空。
2. 本回合有使用者親自輸入的訊息，但 reply.md 沒有在那之後更新。
3. 看板超出版面（行數 >25、非工作行、行過長）。
4. 主控收件檔有新回報，或本 session 改過檔，但看板未在那之後更新。
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller_common as cc  # noqa: E402

WINDOW = 20 * 60
MAX_LINES = 25
MAX_CHARS = 32
SKIP_SUFFIX = (".log", ".jsonl", ".sqlite", ".partial")
SKIP_FILES = {cc.BOARD_REL, cc.REPLY_REL}
NON_WORK = ("限制：", "方向：", "規則：", "備忘：", "提醒：")
EDIT_TOOLS = ("Edit", "Write", "NotebookEdit", "edit_file", "write_file")


def board_problem(text: str) -> str:
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if len(lines) > MAX_LINES:
        return f"{len(lines)} 行，上限 {MAX_LINES}"
    for ln in lines:
        body = ln.lstrip("-* ").strip()
        if body.startswith(NON_WORK):
            return f"非工作行「{body[:12]}…」"
        if not ln.startswith(("#", "**")) and not body.startswith("方向檔：") and len(body) > MAX_CHARS:
            return f"行過長（{len(body)} 字）「{body[:12]}…」"
    return ""


def block(reason: str) -> int:
    print(json.dumps({"decision": "block", "reason": reason}, ensure_ascii=False))
    return 0


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except Exception:
        return 0
    if data.get("stop_hook_active") or cc.session()[0] == "worker":
        return 0
    root = Path(os.environ.get("PROJECT_DIR") or data.get("cwd") or cc.ROOT)
    board = root / cc.BOARD_REL
    transcript = data.get("transcript_path") or ""
    if not board.is_file() or not transcript:
        return 0
    entries = cc.load_entries(transcript)
    board_content = cc.board_text(root)

    if not cc.assign_section(board_content):
        return block(
            f"看板 {cc.BOARD_REL} 沒有「## 使用者交代」區或該區為空。"
            "請將使用者交代、未結案的工作一項一行寫入。"
        )

    msgs = cc.human_messages(entries)
    if msgs:
        last_ts = msgs[-1][0]
        try:
            reply_mtime = (root / cc.REPLY_REL).stat().st_mtime
        except OSError:
            reply_mtime = 0
        if reply_mtime < last_ts:
            return block(
                f"本回合有使用者訊息，但回覆面板（{cc.REPLY_REL}）沒有更新。"
                "請將簡短結論與待確認事項寫入 reply.md。"
            )

    problem = board_problem(board_content)
    sid = data.get("session_id", "x")
    if problem:
        state = Path(tempfile.gettempdir()) / f"agent-board-shape-{sid}"
        sig = f"{board.stat().st_mtime}"
        try:
            seen = state.read_text() == sig
        except OSError:
            seen = False
        if not seen:
            state.write_text(sig)
            return block(
                f"看板版面不符（{problem}）。看板只放工作與進度："
                f"約 20 行（上限 {MAX_LINES}）、每行 ≤{MAX_CHARS} 字，不放規範或問答。"
            )

    now = time.time()
    board_mtime = board.stat().st_mtime
    changed: list[tuple[float, str]] = []
    inbox_dir = Path(os.environ.get("AGENT_INBOX_DIR") or root / "scripts/herdr/inbox")
    inbox = inbox_dir / "controller.log"
    size_state = Path(tempfile.gettempdir()) / f"agent-inbox-size-{sid}"
    try:
        size = inbox.stat().st_size
        try:
            seen_size = int(size_state.read_text())
        except (OSError, ValueError):
            seen_size = size
        size_state.write_text(str(size))
        if size > seen_size and inbox.stat().st_mtime > board_mtime:
            changed.append((now, "inbox/controller.log（新回報）"))
    except OSError:
        pass
    for mtime, rel in cc.own_edits(entries, root, EDIT_TOOLS):
        if rel in SKIP_FILES or rel.endswith(SKIP_SUFFIX):
            continue
        if mtime > board_mtime and now - mtime < WINDOW:
            changed.append((mtime, rel))
    if not changed:
        return 0
    newest = max(m for m, _ in changed)
    remind_state = Path(tempfile.gettempdir()) / f"agent-board-remind-{sid}"
    try:
        if float(remind_state.read_text()) >= newest:
            return 0
    except (OSError, ValueError):
        pass
    remind_state.write_text(str(newest))
    names = "、".join(rel for _, rel in sorted(changed, reverse=True)[:5])
    return block(
        f"提醒：看板之後有 {len(changed)} 項變動（{names}），{cc.BOARD_REL} 尚未更新。"
        "若工作狀態改變請更新對應行；無狀態變化可直接結束。"
    )


if __name__ == "__main__":
    sys.exit(main())
