@echo off
chcp 65001 >nul
cd /d "%~dp0"

if exist ".venv\Scripts\pythonw.exe" goto run

echo [!] 还没装依赖（没有 .venv）。
if exist "安装环境.exe" (
    echo     正在打开「依赖安装器」，装完再双击一次本文件即可。
    start "" "安装环境.exe"
    exit /b
)
where py >nul 2>nul && (
    echo     尝试用系统 Python 直接安装依赖...
    py -3 -m venv .venv && ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    pause
    exit /b
)
echo     没找到 Python，也没找到 安装环境.exe。
echo     先跑「安装环境.exe」，或自己装 Python 3.10+ 后执行：
echo         py -3 -m pip install -r requirements.txt
pause
exit /b

:run
start "" ".venv\Scripts\pythonw.exe" "kardsgen\gui.py"
