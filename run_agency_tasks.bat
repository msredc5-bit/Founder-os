@echo off
REM run_agency_tasks.bat — Talvenor Agency office tasks, one double-click (Windows, Boss's PC)
REM What it does:
REM   Runs the 3 agency tasks with the live dev brain and saves all output
REM   to agency-tasks-output.txt in this folder:
REM     1) content_plan    - next week's 5-post plan (Facebook, Instagram, LinkedIn)
REM     2) caption_write   - caption pack (Instagram)
REM     3) report_compile  - weekly report draft
REM   Draft-only: nothing is sent, published or spent. Each task takes about
REM   1 minute on the small local model - wait for it to finish.
REM How to use: double-click this file. When it says DONE, the output file
REM   opens automatically - read the drafts there.
REM To stop: close this window.
cd /d "%~dp0"
echo ============================================
echo  Talvenor Agency - Office Tasks (one click)
echo ============================================
where python >nul 2>nul
if errorlevel 1 (
  echo [X] Python not found. Install Python 3.10+ and tick "Add Python to PATH".
  pause
  exit /b 1
)
echo Brain: live dev brain (local model) - drafts only, nothing sent.
echo Output file: agency-tasks-output.txt
echo.
echo Ran on: %date% %time% > agency-tasks-output.txt
echo.
echo [1/3] Weekly 5-post plan...
echo ===== TASK 1: content_plan ===== >> agency-tasks-output.txt
python scripts\run_office.py --business agency --task content_plan --input office-tasks\content-plan.json >> agency-tasks-output.txt 2>&1
if errorlevel 1 (
  echo [X] Task 1 failed - see the error in agency-tasks-output.txt
) else (
  echo [1/3] done.
)
echo.
echo [2/3] Caption pack (Instagram)...
echo. >> agency-tasks-output.txt
echo ===== TASK 2: caption_write ===== >> agency-tasks-output.txt
python scripts\run_office.py --business agency --task caption_write --input office-tasks\caption-pack.json >> agency-tasks-output.txt 2>&1
if errorlevel 1 (
  echo [X] Task 2 failed - see the error in agency-tasks-output.txt
) else (
  echo [2/3] done.
)
echo.
echo [3/3] Weekly report draft...
echo. >> agency-tasks-output.txt
echo ===== TASK 3: report_compile ===== >> agency-tasks-output.txt
python scripts\run_office.py --business agency --task report_compile --input office-tasks\weekly-report.json >> agency-tasks-output.txt 2>&1
if errorlevel 1 (
  echo [X] Task 3 failed - see the error in agency-tasks-output.txt
) else (
  echo [3/3] done.
)
echo.
echo ============================================
echo  DONE. Opening agency-tasks-output.txt ...
echo ============================================
start "" "agency-tasks-output.txt"
pause
