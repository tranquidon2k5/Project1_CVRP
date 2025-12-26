@echo off
cd /d "%~dp0"
set PYTHONPATH=%CD%
uvicorn backend.main:app --reload
pause

