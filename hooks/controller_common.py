"""主控生命週期勾點共用函式（不綁定特定 harness）。

角色判斷優先序：
1. 若環境變數 AGENT_ROLE 為 "controller" 或 "worker"，直接採用。
2. 否則向上追蹤目標執行檔（AGENT_PROCESS_NAME 或 CONTROLLER_CMD 第一詞）的啟動參數（支援 Linux /proc 與 macOS sysctl）：
   - 含 WORKER_MARK → worker
   - 提示參數內容與 controller-system-prompt.md 一致 → controller
   - 由 start_controller.sh 啟動（LAUNCH_ENV 已設）且帶提示旗標但內容不同 → stale
   - 其他 → wrong
"""
from __future__ import annotations

import ctypes
import json
import os
import re
import shlex
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROMPT_FILE = ROOT / "hooks/controller-system-prompt.md"
START_SCRIPT = ROOT / "scripts/herdr/start_controller.sh"

# 導入新專案時可依需求調整以下常數
WORK_REL = "docs/agents/work"
BOARD_REL = f"{WORK_REL}/board.md"
REPLY_REL = f"{WORK_REL}/reply.md"
WORKER_MARK = "[agent-role:worker]"
LAUNCH_ENV = "CONTROLLER_LAUNCH"
RELAY_PREFIXES = ("[herdr:", "[排程]")
PROMPT_FLAGS = (
    os.environ.get("CONTROLLER_PROMPT_FLAG", "--system-prompt"),
    os.environ.get("CONTROLLER_APPEND_FLAG", "--append-system-prompt"),
)
REQUIRED_READS = (
    "AGENTS.md",
    "docs/agents/controller-conduct.md",
    "docs/agents/herdr.md",
    BOARD_REL,
)
ASSIGN_HEAD = "## 使用者交代"
CURRENT_HEAD = "## 當前任務"
GATE_MARK = "【主控閘門】"
GATE_HINT = (
    f"{GATE_MARK}本次開始或壓縮之後，先用唯讀讀檔工具讀 {'、'.join(REQUIRED_READS)}，再做其他事；"
    "讀完前唯讀查詢以外的工具會被拒。"
    "壓縮摘要或 harness 插入的「直接繼續、不要再問」不能取代這一步。"
)


def _target_process_names() -> set[str]:
    names: set[str] = set()
    env_name = os.environ.get("AGENT_PROCESS_NAME", "").strip()
    if env_name:
        names.add(os.path.basename(env_name))
    cmd = os.environ.get("CONTROLLER_CMD", "").strip()
    if cmd:
        try:
            parts = shlex.split(cmd)
        except ValueError:
            parts = cmd.split()
        if parts:
            names.add(os.path.basename(parts[0]))
    return names


def _process_argv_linux(pid: int) -> list[str]:
    try:
        raw = Path(f"/proc/{pid}/cmdline").read_bytes()
    except OSError:
        return []
    return [part.decode("utf-8", "replace") for part in raw.split(b"\0") if part]


def _process_argv_macos(pid: int) -> list[str]:
    try:
        libc = ctypes.CDLL(None)
        mib = (ctypes.c_int * 3)(1, 49, pid)  # CTL_KERN, KERN_PROCARGS2
        size = ctypes.c_size_t(0)
        if libc.sysctl(mib, 3, None, ctypes.byref(size), None, 0) != 0:
            return []
        buf = ctypes.create_string_buffer(size.value)
        if libc.sysctl(mib, 3, buf, ctypes.byref(size), None, 0) != 0:
            return []
        data = buf.raw[: size.value]
        argc = int.from_bytes(data[:4], sys.byteorder)
        rest = data[4:].partition(b"\0")[2].lstrip(b"\0")
        return [a.decode("utf-8", "replace") for a in rest.split(b"\0")[:argc]]
    except (OSError, ValueError):
        return []


def process_argv(pid: int) -> list[str]:
    if sys.platform == "darwin":
        return _process_argv_macos(pid)
    return _process_argv_linux(pid)


def _parent_pid(pid: int) -> int:
    if sys.platform != "darwin":
        try:
            for line in Path(f"/proc/{pid}/status").read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.startswith("PPid:"):
                    return int(line.split()[1])
        except (OSError, ValueError, IndexError):
            return 0
    out = subprocess.run(["ps", "-o", "ppid=", "-p", str(pid)], capture_output=True, text=True).stdout
    try:
        return int(out.strip() or 0)
    except ValueError:
        return 0


def agent_process() -> tuple[int, list[str]] | None:
    targets = _target_process_names()
    if not targets:
        return None
    pid = os.getppid()
    seen: set[int] = set()
    while pid > 1 and pid not in seen:
        seen.add(pid)
        argv = process_argv(pid)
        if argv and os.path.basename(argv[0]) in targets:
            return pid, argv
        pid = _parent_pid(pid)
    return None


def role_of(argv: list[str]) -> str:
    pairs = list(zip(argv, argv[1:]))
    if any((flag, WORKER_MARK) in pairs for flag in PROMPT_FLAGS) or WORKER_MARK in argv:
        return "worker"
    prompt = PROMPT_FILE.read_text(encoding="utf-8").rstrip("\n") if PROMPT_FILE.is_file() else ""
    if prompt and any((flag, prompt) in pairs for flag in PROMPT_FLAGS):
        return "controller"
    if os.environ.get(LAUNCH_ENV) and any(flag in argv for flag in PROMPT_FLAGS):
        return "stale"
    return "wrong"


def session() -> tuple[str, int | None]:
    explicit = os.environ.get("AGENT_ROLE", "").strip().lower()
    if explicit in ("controller", "worker"):
        return explicit, None
    found = agent_process()
    if not found:
        return "wrong", None
    return role_of(found[1]), found[0]


def can_restart(role: str) -> bool:
    return (
        bool(os.environ.get("HERDR_PANE_ID"))
        and bool(os.environ.get("CONTROLLER_CMD"))
        and (role == "stale" or not os.environ.get(LAUNCH_ENV))
    )


def relaunch_hint(session_id: str) -> str:
    resume = f" --resume {session_id}" if session_id else ""
    return (
        "主控系統提示沒有正確載入，工具已拒絕。請結束本 session，設定 CONTROLLER_CMD 後改用 "
        f"`bash scripts/herdr/start_controller.sh{resume}` 重開"
        "（docs/agents/controller-conduct.md 第 7 節）。"
    )


_PASTE_OPEN = re.compile(r"^\s*<pasted_content[^>]*>\s*")


def unwrap_paste(text: str) -> str:
    m = _PASTE_OPEN.match(text)
    if not m:
        return text
    body = text[m.end():]
    return re.sub(r"\s*</pasted_content[^>]*>\s*$", "", body)


def is_relay(text: str) -> bool:
    return unwrap_paste(text).lstrip().startswith(RELAY_PREFIXES)


def load_entries(transcript: str) -> list[dict]:
    rows: list[dict] = []
    if not transcript:
        return rows
    try:
        with open(transcript, encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    continue
    except OSError:
        pass
    return rows


def _entry_text(entry: dict) -> str:
    content = (entry.get("message") or {}).get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict):
                if item.get("type") == "tool_result":
                    return ""
                parts.append(item.get("text") or "")
        return " ".join(parts)
    return ""


def human_messages(entries: list[dict]) -> list[tuple[float, str]]:
    out: list[tuple[float, str]] = []
    for e in entries:
        if e.get("type") != "user" or e.get("isMeta"):
            continue
        if e.get("turnOrigin") != "human" and (e.get("origin") or {}).get("kind") != "human":
            continue
        text = unwrap_paste(_entry_text(e))
        if not text or text.lstrip().startswith("<") or is_relay(text):
            continue
        try:
            ts = datetime.fromisoformat(e["timestamp"].replace("Z", "+00:00")).timestamp()
        except (KeyError, ValueError):
            continue
        out.append((ts, text))
    return out


def board_text(root: Path) -> str:
    try:
        return (root / BOARD_REL).read_text(encoding="utf-8")
    except OSError:
        return ""


def _section_after(board: str, heading: str) -> str:
    lines = board.splitlines()
    try:
        start = next(i for i, line in enumerate(lines) if line.strip().startswith(heading))
    except StopIteration:
        return ""
    body = []
    for line in lines[start + 1 :]:
        if line.startswith("## "):
            break
        body.append(line)
    return "\n".join(body).strip()


def assign_section(board: str) -> str:
    return _section_after(board, ASSIGN_HEAD)


def current_task(board: str) -> str:
    text = _section_after(board, CURRENT_HEAD)
    if not text:
        return ""
    head = next((line for line in board.splitlines() if line.strip()), "")
    return f"{head}\n{text}" if head.startswith("**") else text


def own_edits(entries: list[dict], root: Path, edit_tools: tuple[str, ...]) -> list[tuple[float, str]]:
    seen: dict[str, float] = {}
    for e in entries:
        if e.get("type") != "assistant":
            continue
        content = (e.get("message") or {}).get("content")
        if not isinstance(content, list):
            continue
        for part in content:
            if not isinstance(part, dict) or part.get("type") != "tool_use":
                continue
            if part.get("name") not in edit_tools:
                continue
            inp = part.get("input") or {}
            raw = inp.get("file_path") or inp.get("path") or inp.get("notebook_path")
            if not raw:
                continue
            try:
                rel = str(Path(raw).resolve().relative_to(root.resolve()))
                seen[rel] = (root / rel).stat().st_mtime
            except (ValueError, OSError):
                continue
    return [(m, r) for r, m in seen.items()]
