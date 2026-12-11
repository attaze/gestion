@echo off
setlocal
chcp 65001 >nul

cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" goto :missing_venv
if not exist ".env" goto :missing_env

echo Demarrage de QCM Overlay Assistant...
echo Appuyez sur Alt+X ou fermez cette fenetre pour quitter.
echo.

".venv\Scripts\python.exe" main.py
set "EXIT_CODE=%errorlevel%"

if not "%EXIT_CODE%"=="0" goto :app_error
exit /b 0

:missing_venv
echo ============================================================
echo   [ERREUR] Installation incomplete
echo ============================================================
echo.
echo L'environnement virtuel .venv est introuvable.
echo Veuillez d'abord double-cliquer sur "install.bat".
echo.
pause
exit /b 1

:missing_env
echo ============================================================
echo   [ERREUR] Fichier .env introuvable
echo ============================================================
echo.
echo Veuillez lancer "install.bat" ou copier ".env.example" vers ".env"
echo puis renseigner votre cle GEMINI_API_KEY.
echo.
pause
exit /b 1

:app_error
echo.
echo [ERREUR] L'application s'est arretee avec le code %EXIT_CODE%.
echo.
pause
exit /b %EXIT_CODE%
