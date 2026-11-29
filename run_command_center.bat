@echo off
REM run_command_center.bat — One-click Founder Command Center app
REM (Phase 6 follow-up to the wiring, 2026-11-29)
REM One double-click starts EVERYTHING the Command Center needs:
REM   0) Brain key status (keys optional; without them the brain
REM      stays mock and the chat understands by keyword).
REM   1) sync_status.py — refreshes dashboards\status.json.
REM   2) The taskboard server (http://127.0.0.1:8766) in its own
REM      window — this is the server the chat + approvals need.
REM      It is NOT minimized: it prints the per-run approval token
REM      Boss types into the Approval Center.
REM   3) The dashboard server (http://127.0.0.1:8765) in its own
REM      (minimized) window.
REM   4) scripts\app_health.py checks BOTH servers are actually up.
REM   5) Opens the Founder Command Center in the browser.
REM   If the taskboard did not start, the dashboard still opens and
REM   shows a clear server-down note — never a fake "live" state.
REM   If the dashboard itself did not start, the browser does NOT open.
REM run_local.bat is UNCHANGED: it still serves the dashboard only.
REM To stop: close the "Talvenor Taskboard" and "Talvenor Dashboard"
REM windows. If a server window from a previous run is still open,
REM close it first ("port busy" otherwise).
cd /d "%~dp0"
echo ============================================
echo  Talvenor Master OS - Founder Command Center
echo ============================================
where python >nul 2>nul
if errorlevel 1 (
echo [X] Python not found. Install Python 3.10+ from python.org,
echo     and tick "Add Python to PATH" during install.
  pause
  exit /b 1
)
echo [0/4] Brain key status (keys optional - dashboard works without them)...
if defined META_API_KEY (
echo       [ok] META_API_KEY is set - Muse Spark key ready for the production brain.
) else (
echo       [ ] META_API_KEY not set - production brain stays locked; see LOCAL-RUN.md Step 5.
)
if defined GEMINI_API_KEY (
echo       [ok] GEMINI_API_KEY is set - Gemini free dev brain ready.
) else (
echo       [ ] GEMINI_API_KEY not set - dev brain stays mock; the chat understands by keyword.
)
echo [1/4] Syncing status (numbers from the real files)...
python scripts\sync_status.py
if errorlevel 1 (
  echo [X] sync_status.py did not run - see the error above.
  pause
  exit /b 1
)
echo [2/4] Starting the taskboard server - http://127.0.0.1:8766 ...
start "Talvenor Taskboard" python scripts\taskboard_server.py
echo [3/4] Starting the dashboard server - http://127.0.0.1:8765 ...
start "Talvenor Dashboard" /min python -m http.server 8765 --bind 127.0.0.1 --directory dashboards
echo [4/4] Checking both servers are up...
python scripts\app_health.py --wait 30
if errorlevel 2 (
  echo [X] The dashboard server did not come up - not opening the browser.
  echo     Close any server windows and run this file again.
  pause
  exit /b 1
)
if errorlevel 1 (
  echo [!] The taskboard server did not come up - the dashboard WILL
  echo     open, but the chat + approvals will show a server-down note
  echo     until you start it (run this file again, or:
  echo     python scripts\taskboard_server.py).
)
echo Opening the Founder Command Center...
start "" "http://127.0.0.1:8765/command-center.html"
echo.
echo Both servers run in their own windows. To stop the app, close the
echo "Talvenor Taskboard" and "Talvenor Dashboard" windows.
pause
