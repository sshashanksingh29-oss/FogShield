@echo off
cd /d "%~dp0"
python -m venv backend\.venv || goto fail
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt fastapi uvicorn || goto fail
cd frontend
call npm.cmd ci || goto fail
echo Ready. Run Start.cmd with Docker Desktop running.
pause
exit /b 0
:fail
echo Setup stopped. Review the error above.
pause
exit /b 1
