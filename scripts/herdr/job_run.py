#!/usr/bin/env python3
"""零依賴長工作執行包裝器：寫入心跳與進度契約（docs/agents/engineering.md 第 7 節）。

僅使用 Python 3 標準庫，不綁定特定 harness。預設解析 `[No. N/ Total M]` 進度行。

用法：
  python3 scripts/herdr/job_run.py --job <id> [--resource <標籤>] [--log <檔>] \
    [--state-dir <目錄>] [--inbox-to <收件人>] [--progress-regex <regex>] \
    [--heartbeat-seconds <秒>] -- <指令...>
"""
from __future__ import annotations

import argparse
import json
import os
import re
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

JOB_ID_RE = re.compile(r"^[A-Za-z0-9._-]+$")
DEFAULT_PROGRESS_RE = r"\[No\.\s*(\d+)\s*/\s*Total\s*(\d+)\]"
MAX_SAMPLES = 20
SCRIPT_DIR = Path(__file__).resolve().parent
INBOX_SCRIPT = SCRIPT_DIR / "inbox.sh"


def atomic_write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def notify_inbox(recipient: str | None, source: str, message: str) -> bool:
    if not recipient or not INBOX_SCRIPT.is_file():
        return False
    try:
        res = subprocess.run(
            ["bash", str(INBOX_SCRIPT), "send", recipient, source, message],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=10,
            check=False,
        )
        return res.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def parse_args(argv: list[str]) -> argparse.Namespace:
    if "--" in argv:
        idx = argv.index("--")
        opts, cmd = argv[:idx], argv[idx + 1 :]
    else:
        opts, cmd = argv, []
    ap = argparse.ArgumentParser(description="長工作心跳與進度追蹤包裝器")
    ap.add_argument("--job", required=True, help="唯一工作名稱（英數與 ._-）")
    ap.add_argument("--resource", default="", help="資源標籤（例：gpu:0,plan:A）")
    ap.add_argument("--log", default="", help="附加寫入的 log 檔路徑")
    ap.add_argument(
        "--state-dir",
        default=os.environ.get("AGENT_JOBS_DIR") or str(SCRIPT_DIR / "active_jobs"),
        help="狀態 JSON 存放目錄",
    )
    ap.add_argument("--inbox-to", default="", help="結束或失敗時通知的收件人名稱")
    ap.add_argument(
        "--progress-regex",
        default=DEFAULT_PROGRESS_RE,
        help="進度行正規表示式（兩個群組分別為 done 與 total）",
    )
    ap.add_argument("--heartbeat-seconds", type=float, default=10.0, help="心跳更新間隔秒數")
    ns = ap.parse_args(opts)
    if not JOB_ID_RE.match(ns.job):
        ap.error("--job 只能包含英數與 ._-")
    if not cmd:
        ap.error("請在 `--` 後提供要執行的指令")
    ns.cmd = cmd
    return ns


def main() -> int:
    ns = parse_args(sys.argv[1:])
    progress_re = re.compile(ns.progress_regex)
    state_path = Path(ns.state_dir) / f"{ns.job}.json"
    log_path = Path(ns.log) if ns.log else None
    if log_path:
        log_path.parent.mkdir(parents=True, exist_ok=True)

    now = time.time()
    lock = threading.Lock()
    stop_event = threading.Event()
    state: dict = {
        "job": ns.job,
        "pid": None,
        "status": "running",
        "done": None,
        "total": None,
        "started_at": now,
        "last_heartbeat": now,
        "last_progress_at": now,
        "progress_samples": [],
        "resource": ns.resource,
        "exit_code": None,
        "last_error": None,
        "log": str(log_path) if log_path else "",
    }

    def flush() -> None:
        with lock:
            atomic_write_json(state_path, dict(state))

    env = os.environ.copy()
    env.setdefault("PYTHONUNBUFFERED", "1")
    popen_kwargs: dict = {
        "stdout": subprocess.PIPE,
        "stderr": subprocess.STDOUT,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
        "bufsize": 1,
        "env": env,
    }
    if os.name == "posix":
        popen_kwargs["start_new_session"] = True

    proc = subprocess.Popen(ns.cmd, **popen_kwargs)
    with lock:
        state["pid"] = proc.pid
    flush()

    def forward_signal(signum: int, _frame: object) -> None:
        if proc.poll() is not None:
            return
        try:
            if os.name == "posix":
                os.killpg(proc.pid, signum)
            else:
                proc.send_signal(signum)
        except OSError:
            pass

    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, forward_signal)

    def heartbeat_loop() -> None:
        interval = max(1.0, ns.heartbeat_seconds)
        while not stop_event.wait(interval):
            with lock:
                if state["status"] != "running":
                    return
                state["last_heartbeat"] = time.time()
            flush()

    hb_thread = threading.Thread(target=heartbeat_loop, daemon=True)
    hb_thread.start()

    last_line = ""
    log_fh = open(log_path, "a", encoding="utf-8") if log_path else None
    try:
        assert proc.stdout is not None
        for line in proc.stdout:
            sys.stdout.write(line)
            sys.stdout.flush()
            if log_fh:
                log_fh.write(line)
                log_fh.flush()
            stripped = line.strip()
            if stripped:
                last_line = stripped
            m = progress_re.search(line)
            if m:
                try:
                    done_val = int(m.group(1))
                    total_val = int(m.group(2))
                except (IndexError, ValueError):
                    continue
                ts = time.time()
                with lock:
                    prev_done = state["done"]
                    state["done"] = done_val
                    state["total"] = total_val
                    state["last_heartbeat"] = ts
                    if prev_done is None or done_val > prev_done:
                        state["last_progress_at"] = ts
                        samples = state["progress_samples"]
                        samples.append([round(ts, 2), done_val])
                        if len(samples) > MAX_SAMPLES:
                            del samples[:-MAX_SAMPLES]
                flush()
        rc = proc.wait()
    finally:
        stop_event.set()
        hb_thread.join(timeout=2)
        if log_fh:
            log_fh.close()

    end_ts = time.time()
    with lock:
        state["last_heartbeat"] = end_ts
        state["exit_code"] = rc
        if rc == 0:
            state["status"] = "done"
            state["last_error"] = None
        else:
            state["status"] = "failed"
            state["last_error"] = last_line[:240] if last_line else f"exit code {rc}"
    flush()

    elapsed = int(max(0.0, end_ts - now))
    if rc == 0:
        progress = f"{state['done']}/{state['total']}" if state["total"] is not None else "完成"
        notified = notify_inbox(ns.inbox_to, ns.job, f"DONE {ns.job} ({progress}, 耗時 {elapsed}s)")
    else:
        err = state["last_error"] or f"exit {rc}"
        log_hint = f" log={log_path}" if log_path else ""
        notified = notify_inbox(ns.inbox_to, ns.job, f"FAILED {ns.job} (rc={rc}): {err}{log_hint}")
    if notified:
        with lock:
            state["notified_exit"] = True
        flush()
    return rc


if __name__ == "__main__":
    sys.exit(main())
