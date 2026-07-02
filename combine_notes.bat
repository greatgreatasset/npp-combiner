@echo off
python "%~dp0combine_notes.py"
if errorlevel 1 (
    echo.
    pause
)
