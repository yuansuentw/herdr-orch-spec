#!/usr/bin/env python3
"""session-start 勾點（startup、resume、clear、compact）：啟動檢查、自動重啟與閘門提示。

- worker：不做任何事。
- controller：注入閘門提示（controller_gate.py 以它界定「本次開始之後」），在 resume/compact 時附上看板摘要。
- 可重啟（在 herdr、已設定 CONTROLLER_CMD，且提示檔改版或未經 start_controller.sh 啟動）：結束本程序並於原 pane 重啟。
- 其他錯誤啟動：提示重開，工具由 controller_gate.py 拒絕。
"""
from __future__ import annotations

import fcntl
import json
import os
import shlex
import signal
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller_common as cc  # noqa: E402


def restart(pid: int, pane: str, command: str) -> int:
    time.sleep(1)
    os.kill(pid, signal.SIGTERM)
    for _ in range(100):
        time.sleep(0.3)
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            time.sleep(1)
            return subprocess.run(["herdr", "pane", "run", pane, command]).returncode
    return 1


def spawn_restart(pid: int, session_id: str, resume: bool) -> None:
    with open(__file__, "rb") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        cmd_env = shlex.quote(os.environ.get("CONTROLLER_CMD", ""))
        command = f"CONTROLLER_CMD={cmd_env} bash {shlex.quote(str(cc.START_SCRIPT))}"
        if resume and session_id:
            command += f" --resume {shlex.quote(session_id)}"
        subprocess.Popen(
            [sys.executable, __file__, "restart", str(pid), os.environ["HERDR_PANE_ID"], command],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            pass_fds=[lock.fileno()],
        )


def output(context: str = "", message: str = "") -> None:
    result: dict = {}
    if context:
        result["hookSpecificOutput"] = {"hookEventName": "SessionStart", "additionalContext": context}
    if message:
        result["systemMessage"] = message
    print(json.dumps(result, ensure_ascii=False))


def main() -> int:
    if sys.argv[1:2] == ["restart"]:
        return restart(int(sys.argv[2]), sys.argv[3], sys.argv[4])
    data = json.load(sys.stdin)
    role, pid = cc.session()
    if role == "worker":
        return 0
    if role == "controller":
        parts = [cc.GATE_HINT]
        if data.get("source") in ("resume", "compact"):
            board = cc.board_text(cc.ROOT)
            task = cc.current_task(board)
            if task:
                parts.append("【壓縮／接續提示：當前任務】\n" + task)
        output(context="\n\n".join(parts))
        return 0
    session_id = data.get("session_id") or ""
    if pid and cc.can_restart(role):
        spawn_restart(pid, session_id, resume=data.get("source") in ("resume", "compact"))
        output(message="主控系統提示沒有載入或已改版：將在同一 pane 以 start_controller.sh 重啟。")
        return 0
    hint = cc.relaunch_hint(session_id)
    output(context=hint, message=hint)
    return 0


if __name__ == "__main__":
    sys.exit(main())
