@echo off
cd /d "%~dp0"
where py >nul 2>&1
if %errorlevel%==0 (
    py -3 divination_gui.py
) else (
    python divination_gui.py
)
if errorlevel 1 pause
