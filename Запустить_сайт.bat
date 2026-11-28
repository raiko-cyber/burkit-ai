@echo off
chcp 65001 >nul
title Проверка ТЗ — AI-агенты (не закрывайте это окно)
cd /d "%~dp0"
echo.
echo   Запускаю сайт системы проверки ТЗ...
echo   Сайт откроется в браузере: http://127.0.0.1:8765
echo   Чтобы выключить сайт — закройте это окно.
echo.
start "" cmd /c "timeout /t 3 >nul & start http://127.0.0.1:8765"
python -m tz_agents web --port 8765
pause
