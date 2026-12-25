#!/usr/bin/env python3
"""prompt-submit 勾點：僅對使用者親自輸入的訊息注入「先想再動」短提示。

worker session 與 agent 間通訊（開頭「[herdr:」「[排程]」）不注入。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller_common as cc  # noqa: E402

THINK = (
    "【先想再動】使用者新訊息。動手前先想：①上下文：前一則對話與剛到的回報在說什麼；"
    "②對照長期目標與現況；③查既有記錄與決策（AGENTS.md、docs/agents/、任務檔）；"
    "④寫出理解與依據。能判斷就動手（一律先問的動作除外），真的判斷不了才反問；"
    "使用者發問以答案回應。要什麼就做什麼，不多做。被質疑先停手查證回答、再確認下一步。"
)


def main() -> int:
    prompt = json.load(sys.stdin).get("prompt") or ""
    if not prompt or cc.is_relay(prompt) or cc.session()[0] == "worker":
        return 0
    print(
        json.dumps(
            {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": THINK}},
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
