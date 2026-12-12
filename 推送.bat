@echo off
chcp 65001 >nul
cd /d "%~dp0"
title kards——东尼算法 · 一键推送到 GitHub
echo ==================================================
echo   kards——东尼算法 · 推送到 GitHub
echo ==================================================
echo.
echo 前提：你已经在这个地址建好了空仓库（不要勾任何初始化选项）：
echo    https://github.com/new?name=kards-dongni-suanfa
echo.
set /p GHUSER=请输入你的 GitHub 用户名（不带 @）:
if "%GHUSER%"=="" goto cancel
set REPO=kards-dongni-suanfa

git rev-parse --is-inside-work-tree >nul 2>&1
if errorlevel 1 (
  echo [x] 当前目录不是 git 仓库，请把本文件放在项目根目录运行
  pause
  exit /b 1
)

git remote get-url origin >nul 2>&1
if errorlevel 1 (
  git remote add origin https://github.com/%GHUSER%/%REPO%.git
) else (
  git remote set-url origin https://github.com/%GHUSER%/%REPO%.git
)
echo.
echo [1/3] 推送 main 分支（第一次会弹出登录窗口，选 Sign in with browser）...
git push -u origin main
if errorlevel 1 goto fail

echo.
echo [2/3] 推送 tag v1.0.0 ...
git push origin v1.0.0
if errorlevel 1 goto fail

echo.
echo [3/3] 完成，正在打开 Release 上传页...
start "" "https://github.com/%GHUSER%/%REPO%/releases/new?tag=v1.0.0"
echo 记得在这个页面把 F:\kards\dist\kards——东尼算法_v1.0.0.zip 拖进附件框
pause
exit /b 0

:fail
echo.
echo [x] 推送失败。常见原因：
echo     1) GitHub 上还没建这个仓库
echo     2) 用户名打错
echo     3) 网络/代理问题（git config --global http.proxy http://127.0.0.1:7897）
pause
exit /b 1

:cancel
echo 已取消
pause
exit /b 1
