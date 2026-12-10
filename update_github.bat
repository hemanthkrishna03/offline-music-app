
@echo off
title Music PWA - GitHub Update

echo =====================================
echo       Updating Music PWA on GitHub
echo =====================================

git add -A

git diff --cached --quiet
if %errorlevel%==0 (
    echo.
    echo No changes detected. Nothing to upload.
    pause
    exit /b 0
)

set /p message="Enter commit message: "

if "%message%"=="" set message=Update Music PWA

git commit -m "%message%"

if errorlevel 1 (
    echo.
    echo Commit failed. Please check the error.
    pause
    exit /b 1
)

git push

if errorlevel 1 (
    echo.
    echo GitHub push failed. Please check the error.
    pause
    exit /b 1
)

echo.
echo =====================================
echo       GitHub Updated Successfully!
echo =====================================
pause
