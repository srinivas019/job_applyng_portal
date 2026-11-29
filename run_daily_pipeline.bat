@echo off
REM ═══════════════════════════════════════════════════════════════════
REM  Autonomous AI Job Agent — Daily 9 AM Scheduled Pipeline Runner
REM  This script is called by Windows Task Scheduler every day at 09:00
REM ═══════════════════════════════════════════════════════════════════

cd /d "c:\Users\mamid\OneDrive\Desktop\final_project"
call .venv\Scripts\activate.bat
python main.py --run-now
