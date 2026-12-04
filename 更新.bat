@echo off
cd /d "%~dp0"
title CVDmanager 一键更新

echo ==========================================
echo    CVDmanager 一键更新
echo ==========================================
echo.
echo 更新只会替换代码，你的实验数据（data 文件夹）不受影响。
echo 更新前建议先关闭正在运行的系统窗口。
echo.

REM ---------- 情况 1：不是 Git 仓库（ZIP 下载的用户），直接走手动更新 ----------
if not exist ".git" goto MANUAL

REM ---------- 情况 2：没装 Git ----------
where git >nul 2>nul
if errorlevel 1 (
    echo [提示] 没有检测到 Git，无法在线更新。
    goto MANUAL
)

REM ---------- 情况 3：正常 git pull ----------
echo 正在从 GitHub 拉取最新代码...
git pull
if errorlevel 1 (
    echo.
    echo [提示] 在线更新失败（通常是网络连不上 GitHub）。
    goto MANUAL
)

echo.
echo 代码已更新。正在同步依赖（如有新增库会自动安装）...
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
)
echo.
echo [√] 更新完成！双击 启动.bat 即可使用新版。
pause
exit /b 0

REM ---------- 手动更新：下载 ZIP 替换代码 ----------
:MANUAL
echo.
echo ==========================================
echo  可以改用手动更新（1 分钟搞定）：
echo ==========================================
echo  1. 按回车后自动打开代码包下载页（或手动访问：
echo     https://github.com/Liu-int99/CVD-Manager 然后点
echo     Code -^> Download ZIP）
echo  2. 解压下载的 ZIP
echo  3. 把解压出来的【代码文件和文件夹】复制到本文件夹，
echo     覆盖旧文件即可（包括 backend、static、启动脚本等）
echo  4. 【不要删除】本文件夹里的 data 和 .venv！
echo     data 是你的实验数据，.venv 是已装好的运行环境
echo  5. 双击 启动.bat 继续使用
echo ==========================================
echo.
pause
start "" "https://github.com/Liu-int99/CVD-Manager/archive/refs/heads/main.zip"
pause
