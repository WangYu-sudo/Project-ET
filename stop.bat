@echo off
setlocal
cd /d "%~dp0"

echo Shutting down MySQL ...
mysql-5.6.16-win32\bin\mysqladmin.exe -u root -h 127.0.0.1 -P 3307 shutdown >nul 2>&1
if errorlevel 1 (
    echo MySQL is not running.
) else (
    echo MySQL stopped.
)
echo.
echo If the web app window is still open, close it manually.
pause
