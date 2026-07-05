@echo off
chcp 65001 >nul
echo ============================================
echo   跨境电商系统停止
echo ============================================

echo.
echo 停止 API 服务...
taskkill /FI "WINDOWTITLE eq 跨境电商API" /F 2>nul
taskkill /IM uvicorn.exe /F 2>nul

echo.
echo 停止 PostgreSQL...
"C:\Program Files\PostgreSQL\17\bin\pg_ctl" -D "C:\Users\kasxb\pgdata" stop 2>nul

echo.
echo 系统已停止
pause
