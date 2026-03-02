@echo off
setlocal EnableDelayedExpansion

:: Get current folder name
for %%I in ("%cd%") do set FOLDER_NAME=%%~nI

:: Get formatted Date + Time
for /f "delims=" %%i in ('powershell -Command "Get-Date -Format \"yyyy-MM-dd HH:mm:ss\""') do set COMMIT_TIME=%%i

echo ==============================
echo Folder Name: %FOLDER_NAME%
echo Commit Stamp: %COMMIT_TIME%
echo ==============================

:: Initialize git if not present
if not exist ".git" (
    echo Initializing Git repository...
    git init
    git branch -M main
)

:: Add all files
git add .

:: Commit (skip if nothing to commit)
git diff --cached --quiet
if errorlevel 1 (
    git commit -m "Commit time: %COMMIT_TIME%"
) else (
    echo Nothing to commit.
)

:: Check if remote exists
git remote get-url origin >nul 2>nul
if errorlevel 1 (
    echo Creating GitHub repository...
    gh repo create %FOLDER_NAME% --public --source=. --remote=origin
)

:: Push
git push -u origin main

echo Done.
pause