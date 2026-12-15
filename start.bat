@echo off
setlocal
cd /d "%~dp0"

set "MYSQL_HOME=%~dp0mysql-5.6.16-win32"
set "MYSQL_BIN=%MYSQL_HOME%\bin"

REM ---------- 1. start MySQL on port 3307 ----------
"%MYSQL_BIN%\mysqladmin.exe" -u root -h 127.0.0.1 -P 3307 ping >nul 2>&1
if errorlevel 1 (
    echo [1/3] Starting MySQL ...
    start "MySQL" /MIN "%MYSQL_BIN%\mysqld.exe" --defaults-file="%MYSQL_HOME%\my.ini" --basedir="%MYSQL_HOME%" --datadir="%MYSQL_HOME%\data"
) else (
    echo [1/3] MySQL is already running
)

REM ---------- 2. wait until MySQL is ready ----------
set "READY="
for /l %%i in (1,1,60) do (
    if not defined READY (
        "%MYSQL_BIN%\mysqladmin.exe" -u root -h 127.0.0.1 -P 3307 ping >nul 2>&1
        if not errorlevel 1 set "READY=1"
        if not defined READY ping -n 2 127.0.0.1 >nul
    )
)
if not defined READY (
    echo [ERROR] MySQL failed to start.
    echo         Check mysql-5.6.16-win32\data\mysql-error.log
    pause
    exit /b 1
)

REM ---------- 3. make sure database and account exist ----------
echo [2/3] Preparing database ...
"%MYSQL_BIN%\mysql.exe" -u root -h 127.0.0.1 -P 3307 -e "CREATE DATABASE IF NOT EXISTS exam CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci;" >nul 2>&1
"%MYSQL_BIN%\mysql.exe" -u root -h 127.0.0.1 -P 3307 -e "GRANT ALL PRIVILEGES ON exam.* TO 'exam'@'%%' IDENTIFIED BY '123456'; GRANT ALL PRIVILEGES ON exam.* TO 'exam'@'localhost' IDENTIFIED BY '123456'; FLUSH PRIVILEGES;" >nul 2>&1

REM ---------- 4. start the exam system ----------
echo [3/3] Starting exam system ...
echo.
echo ============================================================
echo   Exam system is running
echo   Local:  http://127.0.0.1:5000
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /c:"IPv4"') do (
    for /f "tokens=* delims= " %%b in ("%%a") do echo   LAN:    http://%%b:5000
)
echo   Admin:  admin / admin
echo   Close this window to stop the web app.
echo   Run stop.bat to stop MySQL.
echo ============================================================
echo.

set "DATABASE_URL=mysql+pymysql://exam:123456@127.0.0.1:3307/exam?charset=utf8mb4"
set "FLASK_ENV=production"
set "PORT=5000"

"%~dp0python\python.exe" "%~dp0run.py"

echo.
echo Web app stopped. Shutting down MySQL ...
"%MYSQL_BIN%\mysqladmin.exe" -u root -h 127.0.0.1 -P 3307 shutdown >nul 2>&1
echo Done.
pause
