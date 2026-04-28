@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

echo ================================================================
echo   视频报价筛查工具 - 安装程序
echo ================================================================
echo.

set "PY_CMD="
py -3 --version >nul 2>&1
if not errorlevel 1 set "PY_CMD=py -3"
if not defined PY_CMD (
    python --version >nul 2>&1
    if not errorlevel 1 set "PY_CMD=python"
)

if not defined PY_CMD (
    echo [错误] 未检测到 Python，请先安装 Python 3.8 或以上版本。
    echo 下载地址：https://www.python.org/downloads/
    echo 安装时务必勾选 "Add Python to PATH"
    pause
    exit /b 1
)

"%ComSpec%" /c %PY_CMD% installer.py
pause
