@echo off
REM Windows launcher for running SpectraFind from the source code (double-click).
REM First run creates a private Python environment in .venv and installs the requirements (several minutes).
cd /d "%~dp0.."
if not exist .venv\Scripts\pythonw.exe (
  py -3.12 -m venv .venv || python -m venv .venv || (echo Python 3.12 is required: https://www.python.org/downloads/ & pause & exit /b 1)
  .venv\Scripts\python -m pip install --upgrade pip
  .venv\Scripts\python -m pip install -r requirement.txt || (pause & exit /b 1)
)
start "" .venv\Scripts\pythonw.exe main.py
