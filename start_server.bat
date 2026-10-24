@echo off
rem Double-click to start (or restart) the arsenic report server. Close this window to stop it.
rem The work is done in start_server.ps1; Bypass applies to this one run only, no setting is changed.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start_server.ps1" %*
if errorlevel 1 pause
