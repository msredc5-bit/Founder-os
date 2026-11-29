#!/usr/bin/env python3
"""One-click app startup health check (Founder Command Center).

Polls the two local servers the one-click app starts and prints
one honest line per service — never a fake "live" state:

  [ok] dashboard http://127.0.0.1:8765/ (up after Ns)
  [ok] taskboard http://127.0.0.1:8766/api/health (up after Ns)
  [X]  taskboard ... (not responding after Ns)

Exit codes: 0 = both up; 1 = dashboard up, taskboard down;
2 = dashboard down (the app cannot open the browser then).
Used by run_command_center.bat and standalone:
  python3 scripts/app_health.py [--wait 30]
  python3 scripts/app_health.py --dashboard-port 18765 \
      --taskboard-port 18766 --wait 5
Stdlib only. No network beyond localhost, no state written.
"""
import argparse
import sys
import time
import urllib.error
import urllib.request


def _probe(url, timeout=2):
    """True only on an HTTP 200. Any error / other status is down."""
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return resp.status == 200
    except Exception:  # noqa: BLE001 — down is down, whatever the cause
        return False


def check_health(host="127.0.0.1", dashboard_port=8765,
                 taskboard_port=8766, wait=30, probe=_probe):
    """Poll both services until both are up or `wait` seconds pass.
    Returns (exit_code, dashboard_ok, taskboard_ok, elapsed_s)."""
    dash_url = f"http://{host}:{dashboard_port}/"
    task_url = f"http://{host}:{taskboard_port}/api/health"
    started = time.time()
    dash_ok = task_ok = False
    while True:
        if not dash_ok:
            dash_ok = probe(dash_url)
        if not task_ok:
            task_ok = probe(task_url)
        if dash_ok and task_ok:
            break
        if time.time() - started >= max(0, wait):
            break
        time.sleep(1)
    elapsed = time.time() - started
    if dash_ok and task_ok:
        return 0, True, True, elapsed
    if not dash_ok:
        return 2, False, task_ok, elapsed
    return 1, True, False, elapsed


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1",
                        help="bind host to probe (default 127.0.0.1)")
    parser.add_argument("--dashboard-port", type=int, default=8765)
    parser.add_argument("--taskboard-port", type=int, default=8766)
    parser.add_argument("--wait", type=int, default=30,
                        help="seconds to wait for both servers")
    args = parser.parse_args(argv)
    code, dash_ok, task_ok, elapsed = check_health(
        host=args.host, dashboard_port=args.dashboard_port,
        taskboard_port=args.taskboard_port, wait=args.wait)
    print(f"[{'ok' if dash_ok else 'X'}] dashboard "
          f"http://{args.host}:{args.dashboard_port}/ "
          f"({'up' if dash_ok else 'not responding'} "
          f"after {elapsed:.0f}s)")
    print(f"[{'ok' if task_ok else 'X'}] taskboard "
          f"http://{args.host}:{args.taskboard_port}/api/health "
          f"({'up' if task_ok else 'not responding'} "
          f"after {elapsed:.0f}s)")
    if code == 0:
        print("Both servers are up — the Command Center can open.")
    elif code == 1:
        print("Dashboard is up, taskboard is NOT — the Command Center "
              "will open and show a server-down note for chat + "
              "approvals. Start the taskboard and refresh.")
    else:
        print("Dashboard is NOT up — not opening the browser. Close "
              "any server windows and run run_command_center.bat again.")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
