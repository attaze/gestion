@echo off
setlocal enabledelayedexpansion
chcp 65001 >nul

cd /d "%~dp0"

echo ============================================================
echo   Installation - QCM Overlay Assistant (Windows)
echo ============================================================
echo.

REM 1. Verifier que Python 3.10+ est installe
set "PYTHON_CMD="
python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
if not errorlevel 1 (
    set "PYTHON_CMD=python"
) else (
    py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
    if not errorlevel 1 (
        set "PYTHON_CMD=py -3"
    )
)

if not defined PYTHON_CMD (
    echo [ERREUR] Python 3.10 ou superieur est introuvable sur cet ordinateur.
    echo.
    echo Telechargez Python ici : https://www.python.org/downloads/
    echo IMPORTANT : Cochez la case "Add python.exe to PATH" lors de l'installation.
    echo Relancez ensuite install.bat.
    echo.
    pause
    exit /b 1
)

for /f "delims=" %%v in ('!PYTHON_CMD! --version 2^>^&1') do echo [OK] %%v detecte.

REM 2. Creer l'environnement virtuel .venv
if not exist ".venv\Scripts\python.exe" (
    echo.
    echo [1/3] Creation de l'environnement virtuel (.venv)...
    !PYTHON_CMD! -m venv .venv
    if errorlevel 1 (
        echo [ERREUR] Impossible de creer l'environnement virtuel .venv.
        pause
        exit /b 1
    )
) else (
    echo [1/3] Environnement virtuel .venv deja present.
)

REM 3. Installer les dependances via .venv\Scripts\pip.exe
echo.
echo [2/3] Installation des dependances Python...
".venv\Scripts\pip.exe" install -r requirements.txt
if errorlevel 1 (
    echo.
    echo [ERREUR] L'installation des dependances a echoue.
    echo Verifiez votre connexion Internet puis relancez install.bat.
    pause
    exit /b 1
)

REM 4. Preparer le fichier .env
echo.
if not exist ".env" (
    echo [3/3] Creation du fichier .env a partir de .env.example...
    copy /Y ".env.example" ".env" >nul
    if errorlevel 1 (
        echo [ERREUR] Impossible de copier .env.example vers .env.
        pause
        exit /b 1
    )
    echo.
    echo ============================================================
    echo   Installation terminee !
    echo ============================================================
    echo.
    echo Le Bloc-notes va ouvrir le fichier ".env".
    echo 1. Collez votre cle API apres : GEMINI_API_KEY=
    echo 2. Enregistrez (Ctrl+S) et fermez le Bloc-notes.
    echo 3. Double-cliquez sur "start.bat" pour lancer l'assistant.
    echo.
    start "" notepad.exe ".env"
) else (
    echo [3/3] Le fichier .env existe deja (conserve tel quel).
    echo.
    echo ============================================================
    echo   Installation terminee !
    echo ============================================================
    echo.
    echo Double-cliquez sur "start.bat" pour lancer l'assistant.
    echo.
)

pause
exit /b 0
