@echo off
cd /d "%~dp0"
set AWS_DEFAULT_REGION=ap-south-1
set SAM_CLI_TELEMETRY=0
call sam build
if errorlevel 1 goto end
call sam local start-api --host 127.0.0.1 --port 3000 --warm-containers EAGER
:end
pause
