@echo off
echo ========================================
echo AI视频生成系统 - 启动脚本
echo ========================================
echo.

echo [1/2] 启动后端服务...
start "AI视频生成后端" cmd /k "cd /d %~dp0.. && python web/app.py"

timeout /t 3 /nobreak > nul

echo [2/2] 启动前端服务...
start "AI视频生成前端" cmd /k "cd /d %~dp0frontend && npm run dev"

echo.
echo ========================================
echo 服务启动中，请稍候...
echo 后端: http://localhost:8000
echo 前端: http://localhost:3000
echo ========================================
echo.
echo 按任意键关闭此窗口...
pause > nul
