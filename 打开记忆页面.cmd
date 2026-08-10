@echo off
setlocal
chcp 65001 >nul
set "PROJECT_ROOT=%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%PROJECT_ROOT%scripts\build-memory-viewer.ps1" -ProjectRoot "%PROJECT_ROOT%" -Open
if errorlevel 1 (
  echo.
  echo 记忆页面生成失败，请查看上面的错误信息。
  pause
  exit /b 1
)
exit /b 0
