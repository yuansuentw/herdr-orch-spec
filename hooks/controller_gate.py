#!/usr/bin/env python3
"""pre-tool-use 勾點（參考實作）：主控閘門。worker 不受限。

0. 錯誤啟動且不可自動重啟：拒絕所有工具。提示檔改版且在 herdr：拒絕該次工具並觸發重啟接回。
1. 每次開始或壓縮之後，成功讀取 cc.REQUIRED_READS 之前，只准唯讀查詢工具。
2. 編輯工具只准寫入 WORK_REL 與暫存工作區；shell 工具只擋明顯寫入專案其他路徑。
   （若專案允許主控改特定文件，可加入 EXTRA_ALLOWED_BASES。）
"""
from __future__ import annotations

import json
import os
import re
import shlex
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller_common as cc  # noqa: E402
from controller_start import spawn_restart  # noqa: E402

# 導入新專案時，請對應為目標 harness 實際的工具名稱（不區分大小寫比對）
READ_ONLY_TOOLS = ("read", "read_file", "grep", "glob", "search")
EDIT_TOOLS = ("edit", "write", "edit_file", "write_file", "notebookedit")
SHELL_TOOLS = ("bash", "shell", "run_command")

PROJECT = os.path.realpath(cc.ROOT)
WORK = os.path.join(PROJECT, cc.WORK_REL)
# 若專案允許主控直接編修規範文件，可加入如 os.path.join(PROJECT, "docs/agents")
EXTRA_ALLOWED_BASES: tuple[str, ...] = ()
SCRATCH_PREFIXES = tuple(
    p for p in os.environ.get("AGENT_SCRATCH_PREFIXES", "/tmp/agent-:/private/tmp/agent-").split(":") if p
)
PUNCTUATION = "();<>|&\n"
HEREDOC = re.compile(r"(?<!<)<<(?!<)-?\s*\\?(['\"]?)([A-Za-z_]\w*)\1")


def _extract_path(tool_input: dict) -> str:
    return str(tool_input.get("file_path") or tool_input.get("path") or tool_input.get("notebook_path") or "")


def unread(transcript: str) -> list[str]:
    wanted = {os.path.realpath(cc.ROOT / rel): rel for rel in cc.REQUIRED_READS}
    pending: dict[str, str] = {}
    done: set[str] = set()
    read_names = {"read", "read_file"}
    try:
        fh = open(transcript, encoding="utf-8", errors="ignore")
    except OSError:
        return list(cc.REQUIRED_READS)
    with fh:
        for line in fh:
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            attachment = entry.get("attachment") or {}
            started = (
                attachment.get("type") == "hook_additional_context"
                and attachment.get("hookEvent") in ("SessionStart", "session-start")
                and cc.GATE_MARK in str(attachment.get("content"))
            )
            if started or entry.get("subtype") == "compact_boundary":
                pending.clear()
                done.clear()
                continue
            content = (entry.get("message") or {}).get("content")
            if not isinstance(content, list):
                continue
            for item in content:
                if not isinstance(item, dict):
                    continue
                if item.get("type") == "tool_use" and str(item.get("name", "")).lower() in read_names:
                    raw = _extract_path(item.get("input") or {})
                    if raw:
                        path = os.path.realpath(raw)
                        if path in wanted:
                            pending[item.get("id")] = wanted[path]
                elif (
                    item.get("type") == "tool_result"
                    and item.get("tool_use_id") in pending
                    and not item.get("is_error")
                ):
                    done.add(pending[item["tool_use_id"]])
    return [rel for rel in cc.REQUIRED_READS if rel not in done]


def inside(path: str, base: str) -> bool:
    return path == base or path.startswith(base + os.sep)


def resolve(path: str, cwd: str) -> str:
    return os.path.realpath(os.path.join(cwd, os.path.expanduser(path)))


def is_allowed_write(path: str) -> bool:
    if inside(path, PROJECT):
        return any(inside(path, base) for base in (WORK, *EXTRA_ALLOWED_BASES))
    return any(path.startswith(prefix) for prefix in SCRATCH_PREFIXES)


def strip_heredocs(command: str) -> str:
    kept, ends = [], []
    for line in command.replace("\\\n", " ").split("\n"):
        if ends:
            if line.strip() == ends[0]:
                ends.pop(0)
        elif not line.lstrip().startswith("#"):
            kept.append(line)
            ends += [m.group(2) for m in HEREDOC.finditer(line)]
    return "\n".join(kept)


def command_targets(words: list[str]) -> list[str]:
    while words and re.match(r"[A-Za-z_]\w*=", words[0]):
        words = words[1:]
    if not words:
        return []
    name, args = os.path.basename(words[0]), words[1:]
    if name == "tee":
        return [a for a in args if not a.startswith("-")]
    if name != "sed" or not any(a.startswith("--in-place") or re.match(r"-[A-Za-z]*i", a) for a in args):
        return []
    files, script_flag, i = [], False, 0
    while i < len(args):
        if args[i] in ("-e", "-f"):
            script_flag = True
            i += 2
            continue
        if args[i] and not args[i].startswith("-"):
            files.append(args[i])
        i += 1
    return files if script_flag else files[1:]


def write_targets(command: str) -> list[str]:
    lexer = shlex.shlex(strip_heredocs(command), posix=True, punctuation_chars=PUNCTUATION)
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    lexer.commenters = ""
    try:
        tokens = iter(list(lexer) + [";"])
    except ValueError:
        return []
    targets: list[str] = []
    words: list[str] = []
    for token in tokens:
        if not token or any(ch not in PUNCTUATION for ch in token):
            words.append(token)
        elif "(" not in token and ">" in token:
            if words and words[-1].isdigit():
                words.pop()
            target = next(tokens, "")
            if not (token.endswith("&") and (target.isdigit() or target == "-")):
                targets.append(target)
        elif "(" not in token and "<" in token:
            next(tokens, None)
        else:
            targets += command_targets(words)
            words = []
    return targets


def blocked_shell_targets(command: str, cwd: str) -> list[str]:
    blocked = []
    for target in write_targets(command):
        if not target or "$" in target or "`" in target:
            continue
        path = resolve(target, cwd)
        if inside(path, PROJECT) and not is_allowed_write(path):
            blocked.append(target)
    return blocked


def deny_reason(data: dict) -> str:
    role, pid = cc.session()
    if role == "worker":
        return ""
    session_id = data.get("session_id") or ""
    if role != "controller" and not cc.can_restart(role):
        return cc.relaunch_hint(session_id)
    if role == "stale" and pid:
        spawn_restart(pid, session_id, resume=True)
        return (
            "主控系統提示檔已改版，本次工具不執行：將結束本 session 並於原 pane 以 "
            "start_controller.sh 接回同一對話（docs/agents/controller-conduct.md 第 7 節）。"
        )
    tool_name = str(data.get("tool_name") or "").lower()
    if tool_name in READ_ONLY_TOOLS:
        return ""
    missing = unread(data.get("transcript_path") or "")
    if missing:
        return (
            f"{cc.GATE_MARK}本次開始或壓縮之後還沒讀規範與看板。先用唯讀讀檔工具讀：{'、'.join(missing)}。"
            "讀完前只能使用唯讀查詢工具。"
        )
    tool_input = data.get("tool_input") or {}
    cwd = data.get("cwd") or PROJECT
    rule = (
        f"主控不改程式與文件，只能寫 {cc.WORK_REL}/ 與暫存工作區；"
        "其他修改請寫任務檔派 worker（docs/agents/herdr.md 第 3 節）。"
    )
    if tool_name in EDIT_TOOLS:
        raw = _extract_path(tool_input)
        if raw and not is_allowed_write(resolve(raw, cwd)):
            return f"{cc.GATE_MARK}拒絕寫入 {raw}：{rule}"
    if tool_name in SHELL_TOOLS:
        cmd = str(tool_input.get("command") or tool_input.get("CommandLine") or "")
        blocked = blocked_shell_targets(cmd, cwd)
        if blocked:
            return f"{cc.GATE_MARK}拒絕寫入 {'、'.join(blocked)}：{rule}"
    return ""


def main() -> int:
    reason = deny_reason(json.load(sys.stdin))
    if reason:
        print(
            json.dumps(
                {
                    "hookSpecificOutput": {
                        "hookEventName": "PreToolUse",
                        "permissionDecision": "deny",
                        "permissionDecisionReason": reason,
                    }
                },
                ensure_ascii=False,
            )
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
