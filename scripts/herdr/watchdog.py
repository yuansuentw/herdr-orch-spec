#!/usr/bin/env python3
"""零依賴雙門檻看門狗與大尺度總覽面板（docs/agents/engineering.md 第 7 節）。

僅使用 Python 3 標準庫，不綁定特定 harness。
讀取 active_jobs/*.json，顯示整體進度／速率／ETA／資源／異常，
僅在 dead / stalled / failed 狀態切換時送一則收件檔通知（正常運行不洗版）。

用法：
  python3 scripts/herdr/watchdog.py [--state-dir <目錄>] [--interval <秒>]
    [--heartbeat-timeout <秒>] [--stall-timeout <秒>] [--inbox-to <收件人>] [--once]
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
INBOX_SCRIPT = SCRIPT_DIR / "inbox.sh"


def pid_alive(pid: int | None) -> bool:
    if not pid or pid <= 0:
        return False
    if os.name == "posix":
        try:
            os.kill(pid, 0)
            return True
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
    # Windows 等非 POSIX 環境退回為未知（交由心跳逾時判斷）
    return True


def fmt_duration(seconds: float | None) -> str:
    if seconds is None or seconds < 0:
        return "-"
    s = int(seconds)
    if s < 60:
        return f"{s}s"
    m, sec = divmod(s, 60)
    if m < 60:
        return f"{m}m{sec:02d}s" if m < 10 else f"{m}m"
    h, m = divmod(m, 60)
    return f"{h}h{m:02d}m"


def rate_and_eta(job: dict) -> tuple[str, str]:
    done = job.get("done")
    total = job.get("total")
    samples = job.get("progress_samples") or []
    rate_per_min: float | None = None
    if len(samples) >= 2:
        t0, d0 = samples[0]
        t1, d1 = samples[-1]
        if t1 > t0 and d1 > d0:
            rate_per_min = (d1 - d0) / ((t1 - t0) / 60.0)
    if rate_per_min is None:
        return "-", "-"
    rate_str = f"{rate_per_min:.1f}/m"
    if total is not None and done is not None and total >= done and rate_per_min > 0:
        eta_sec = (total - done) / (rate_per_min / 60.0)
        return rate_str, fmt_duration(eta_sec)
    return rate_str, "-"


def effective_status(job: dict, now: float, hb_timeout: float, stall_timeout: float) -> tuple[str, str]:
    raw = str(job.get("status") or "unknown")
    if raw != "running":
        return raw, str(job.get("last_error") or "")
    pid = job.get("pid")
    if not pid_alive(pid):
        return "dead", f"PID {pid} 已不存在"
    last_hb = float(job.get("last_heartbeat") or 0)
    if last_hb and (now - last_hb) > hb_timeout:
        return "dead", f"心跳停更 {fmt_duration(now - last_hb)}"
    last_prog = float(job.get("last_progress_at") or last_hb or 0)
    if last_prog and (now - last_prog) > stall_timeout:
        return "stalled", f"進展停滯 {fmt_duration(now - last_prog)}"
    return "running", ""


def load_jobs(state_dir: Path) -> list[dict]:
    if not state_dir.is_dir():
        return []
    jobs: list[dict] = []
    for path in sorted(state_dir.glob("*.json")):
        if path.name.startswith("."):
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get("job"):
                jobs.append(data)
        except (OSError, ValueError):
            continue
    return jobs


def notify_inbox(recipient: str | None, message: str) -> None:
    if not recipient or not INBOX_SCRIPT.is_file():
        return
    try:
        subprocess.run(
            ["bash", str(INBOX_SCRIPT), "send", recipient, "watchdog", message],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        pass


def render(rows: list[tuple[dict, str, str]], now: float, state_dir: Path) -> str:
    counts: dict[str, int] = {"running": 0, "done": 0, "dead": 0, "stalled": 0, "failed": 0}
    for _job, st, _reason in rows:
        counts[st] = counts.get(st, 0) + 1
    stamp = datetime.fromtimestamp(now).strftime("%m-%d %H:%M:%S")
    lines = [
        f"=== 批次總覽 ({stamp}) ===",
        (
            f"狀態：RUN {counts['running']} | DONE {counts['done']} | "
            f"STALLED {counts['stalled']} | DEAD {counts['dead']} | FAIL {counts['failed']}"
        ),
    ]
    if not rows:
        lines.append(f"（目前無工作記錄：{state_dir}）")
        return "\n".join(lines)

    alerts: list[str] = []
    lines.append("")
    for job, st, reason in rows:
        name = str(job.get("job"))
        done, total = job.get("done"), job.get("total")
        if total is not None and done is not None and total > 0:
            pct = int(min(100, (done / total) * 100))
            prog = f"{done}/{total} ({pct}%)"
        elif done is not None:
            prog = f"{done}"
        else:
            prog = "-"
        rate_str, eta_str = rate_and_eta(job) if st == "running" else ("-", "-")
        res = str(job.get("resource") or "-")
        hb_age = fmt_duration(now - float(job.get("last_heartbeat") or now))
        tag = st.upper().ljust(7)
        lines.append(f"[{tag}] {name} | {prog} | 速率 {rate_str} | ETA {eta_str} | {res} | hb {hb_age}")
        if st in ("dead", "stalled", "failed"):
            log_path = job.get("log") or "-"
            alerts.append(f"- [{st.upper()}] {name}: {reason or '異常'} | log: {log_path}")

    if alerts:
        lines.append("")
        lines.append("異常待處理：")
        lines.extend(alerts)
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description="雙門檻看門狗與大尺度總覽面板")
    ap.add_argument(
        "--state-dir",
        default=os.environ.get("AGENT_JOBS_DIR") or str(SCRIPT_DIR / "active_jobs"),
        help="active_jobs 目錄",
    )
    ap.add_argument("--interval", type=float, default=5.0, help="重繪與檢查間隔秒數")
    ap.add_argument("--heartbeat-timeout", type=float, default=120.0, help="心跳停更超時秒數（判 dead）")
    ap.add_argument("--stall-timeout", type=float, default=600.0, help="進展停滯超時秒數（判 stalled）")
    ap.add_argument("--inbox-to", default="", help="狀態切換成異常時通知的收件人")
    ap.add_argument("--once", action="store_true", help="只輸出並檢查一次即結束")
    ns = ap.parse_args()

    state_dir = Path(ns.state_dir)
    alerted: dict[str, str] = {}
    interactive = sys.stdout.isatty() and not ns.once

    try:
        while True:
            now = time.time()
            jobs = load_jobs(state_dir)
            rows = [(j, *effective_status(j, now, ns.heartbeat_timeout, ns.stall_timeout)) for j in jobs]
            for job, st, reason in rows:
                name = str(job.get("job"))
                prev = alerted.get(name)
                if st in ("dead", "stalled", "failed") and prev != st:
                    if not (st == "failed" and job.get("notified_exit")):
                        log_hint = f" log={job.get('log')}" if job.get("log") else ""
                        notify_inbox(ns.inbox_to, f"{st.upper()} {name}: {reason}{log_hint}")
                    alerted[name] = st
                elif st in ("running", "done") and prev is not None:
                    alerted.pop(name, None)

            view = render(rows, now, state_dir)
            if interactive:
                sys.stdout.write(f"\033[3J\033[H{view}\033[J\n")
                sys.stdout.flush()
            else:
                print(view, flush=True)
            if ns.once:
                break
            time.sleep(max(1.0, ns.interval))
    except KeyboardInterrupt:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
