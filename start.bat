@echo off
chcp 65001 >nul
echo ============================================
echo   跨境电商系统启动
echo ============================================

set PROJECT_DIR=C:\Users\kasxb\Desktop\跨境电商
set PG_HOME=C:\Program Files\PostgreSQL\17
set PG_DATA=C:\Users\kasxb\pgdata

echo.
echo [1/2] 启动 PostgreSQL...
"%PG_HOME%\bin\pg_ctl" -D "%PG_DATA%" -l "%PG_DATA%\logfile" start 2>nul
if errorlevel 1 (
    echo   PostgreSQL 已在运行或启动失败
) else (
    echo   PostgreSQL 已启动
)

echo.
echo [2/2] 启动 API 服务...
cd /d "%PROJECT_DIR%\api_server"
start "跨境电商API" cmd /c "set PYTHONIOENCODING=utf-8 && python -u -m uvicorn main:app --host 0.0.0.0 --port 8000"

timeout /t 5 /nobreak >nul
echo.
echo ============================================
echo   启动完成!
echo   API 文档: http://localhost:8000/docs
echo   关键词管理: http://localhost:8000/api/keywords
echo ============================================
pause
