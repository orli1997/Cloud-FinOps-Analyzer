@echo off
rem Starts n8n for the Cloud FinOps daily email (08:00 Israel time).
rem Log: %USERPROFILE%\.n8n\autostart.log
set GENERIC_TIMEZONE=Asia/Jerusalem
call "%APPDATA%\npm\n8n.cmd" start >> "%USERPROFILE%\.n8n\autostart.log" 2>&1
