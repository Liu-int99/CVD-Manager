@echo off
cd /d "%~dp0"
title CVDmanager 一键启动

echo ==========================================
echo    CVDmanager - CVD 实验数据管理系统
echo ==========================================
echo.

REM ---------- 1. 检查 Python ----------
set "PY=python"
where py >nul 2>nul && set "PY=py -3"
%PY% --version >nul 2>nul
if errorlevel 1 (
    echo [错误] 没有检测到 Python！
    echo 请先安装 Python 3.10 或更高版本：
    echo   https://registry.npmmirror.com/-/binary/python/
    echo 安装时务必勾选 "Add python.exe to PATH"
    echo.
    pause
    exit /b 1
)

REM ---------- 2. 首次运行：创建虚拟环境并安装依赖 ----------
if not exist ".venv\Scripts\python.exe" (
    echo [首次运行] 正在创建独立虚拟环境 .venv ...
    %PY% -m venv .venv
    if errorlevel 1 (
        echo [错误] 虚拟环境创建失败，请检查 Python 安装。
        pause
        exit /b 1
    )
)
if not exist ".venv\Lib\site-packages\flask" (
    echo [首次运行] 正在安装依赖（使用国内镜像，约 1 分钟）...
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
    if errorlevel 1 (
        echo [错误] 依赖安装失败，请检查网络后重新双击本文件。
        pause
        exit /b 1
    )
)

REM ---------- 3. 启动系统并打开浏览器 ----------
echo.
echo 正在启动系统，启动成功后浏览器会自动打开。
echo 如果没有自动打开，请手动访问： http://127.0.0.1:5000/
echo 使用期间请不要关闭本窗口；关闭本窗口即停止系统。
echo.
".venv\Scripts\python.exe" backend\app.py

echo.
echo 系统已停止。如需再次使用，重新双击 启动.bat 即可。
pause
