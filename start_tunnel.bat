@echo off
rem Double-click during a live defense to expose your local server (including "Run the model")
rem via a temporary Cloudflare Quick Tunnel (*.trycloudflare.com). Close this window to stop both.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start_tunnel.ps1" %*
if errorlevel 1 pause
