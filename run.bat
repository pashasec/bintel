@echo off
REM Bootstrap script for bintel on Windows.
REM First run: creates a virtualenv, installs deps, runs the tool.
REM Subsequent runs: just runs the tool. Idempotent.
REM
REM Usage:   run.bat wmic.exe
REM          run.bat search xsl
REM          run.bat list --platform windows
REM          run.bat update

setlocal enabledelayedexpansion
set "HERE=%~dp0"
set "VENV=%HERE%.venv"
set "SENTINEL=%VENV%\.bintel_installed"

where python >nul 2>nul
if errorlevel 1 (
    echo error: python is required but not installed. Get it from https://python.org
    exit /b 1
)

if not exist "%VENV%" (
    echo [run.bat] creating virtualenv at .venv\ ...
    python -m venv "%VENV%"
    if errorlevel 1 (
        echo error: 'python -m venv' failed.
        exit /b 1
    )
)

call "%VENV%\Scripts\activate.bat"

if not exist "%SENTINEL%" (
    echo [run.bat] installing bintel and dependencies (one-time) ...
    python -m pip install --quiet --upgrade pip
    python -m pip install --quiet -e "%HERE%"
    if errorlevel 1 exit /b 1
    type nul > "%SENTINEL%"
)

REM If first arg is not a known subcommand and doesn't start with '-', treat as `bintel show <name>`.
if "%~1"=="" goto run_app
set "FIRST=%~1"
if "%FIRST:~0,1%"=="-" goto run_app

for %%S in (show search list update info) do (
    if /I "%FIRST%"=="%%S" goto run_app
)

python -m bintel show %*
exit /b %errorlevel%

:run_app
python -m bintel %*
exit /b %errorlevel%
