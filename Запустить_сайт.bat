@echo off
title Burkit AI - do not close this window
cd /d "%~dp0"
echo.
echo   Burkit AI is starting...
echo   Site: http://127.0.0.1:8765  (the browser will open in 3 seconds)
echo   To stop the site, close this window.
echo.
start "" cmd /c "timeout /t 3 >nul & start http://127.0.0.1:8765"
python -m tz_agents web --port 8765
echo.
echo   The site has stopped. If you see an error above, show it to Claude.
pause
