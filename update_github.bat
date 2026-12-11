
@echo off
title Music PWA GitHub Update

echo.
echo ==================================
echo     MUSIC PWA - GITHUB UPDATE
echo ==================================
echo.

cd /d "%~dp0"

echo Checking Git...
git --version
if errorlevel 1 (
    echo.
    echo ERROR: Git is not installed or not available in PATH.
    pause
    exit /b 1
)

echo.
echo Checking project folder...
git rev-parse --show-toplevel
if errorlevel 1 (
    echo.
    echo ERROR: This folder is not a Git repository.
    pause
    exit /b 1
)

echo.
echo Adding changed files...
git add -A
if errorlevel 1 (
    echo ERROR: Could not add files.
    pause
    exit /b 1
)

echo.
git diff --cached --quiet
if not errorlevel 1 (
    echo No new changes to upload.
    pause
    exit /b 0
)

echo.
set /p message=Enter your update message: 
if "%message%"=="" set message=Update Music PWA

echo.
echo Creating commit...
git commit -m "%message%"
if errorlevel 1 (
    echo Commit failed.
    pause
    exit /b 1
)

echo.
echo Uploading to GitHub...
git push
if errorlevel 1 (
    echo GitHub upload failed.
    pause
    exit /b 1
)

echo.
echo SUCCESS! Your changes were pushed to GitHub.
pause
