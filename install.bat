@echo off
setlocal
chcp 65001 >nul

cd /d "%~dp0"

echo ============================================================
echo   Installation - QCM Overlay Assistant (Windows)
echo ============================================================
echo.

if not exist "requirements.txt" goto :missing_files
if not exist ".env.example" goto :missing_files

REM 1. Rechercher Python 3.10+ (PATH, lanceur py, puis emplacements standards)
set "PYTHON_BIN="
set "PYTHON_ARG="
set "PYTHON_OK="

call :check_python python
if defined PYTHON_OK goto :python_found

call :check_python py -3
if defined PYTHON_OK goto :python_found

for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do if not defined PYTHON_OK call :check_python "%%~D\python.exe"
if defined PYTHON_OK goto :python_found

for /d %%D in ("C:\Program Files\Python3*") do if not defined PYTHON_OK call :check_python "%%~D\python.exe"
if defined PYTHON_OK goto :python_found

for /d %%D in ("C:\Python3*") do if not defined PYTHON_OK call :check_python "%%~D\python.exe"
if defined PYTHON_OK goto :python_found

echo [ERREUR] Python 3.10 ou superieur est introuvable sur cet ordinateur.
echo.
echo Telechargez Python ici : https://www.python.org/downloads/
echo IMPORTANT : Cochez la case "Add python.exe to PATH" lors de l'installation.
echo Si vous venez juste de l'installer, fermez puis relancez install.bat.
echo.
pause
exit /b 1

:python_found
echo [OK] Python detecte :
if defined PYTHON_ARG goto :print_py_arg
call "%PYTHON_BIN%" --version
goto :check_venv

:print_py_arg
call "%PYTHON_BIN%" %PYTHON_ARG% --version

:check_venv
REM 2. Creer l'environnement virtuel .venv
echo.
if exist ".venv\Scripts\python.exe" goto :venv_ready

echo [1/3] Creation de l'environnement virtuel .venv...
if defined PYTHON_ARG goto :create_venv_arg
call "%PYTHON_BIN%" -m venv .venv
goto :after_venv

:create_venv_arg
call "%PYTHON_BIN%" %PYTHON_ARG% -m venv .venv

:after_venv
if errorlevel 1 goto :venv_error
goto :install_deps

:venv_ready
echo [1/3] Environnement virtuel .venv deja present.

:install_deps
REM 3. Installer les dependances via .venv\Scripts\pip.exe
echo.
echo [2/3] Installation des dependances Python...
if not exist ".venv\Scripts\pip.exe" goto :install_deps_module
".venv\Scripts\pip.exe" install -r requirements.txt
goto :after_pip

:install_deps_module
".venv\Scripts\python.exe" -m pip install -r requirements.txt

:after_pip
if errorlevel 1 goto :pip_error

REM 4. Preparer le fichier .env
echo.
if exist ".env" goto :env_exists

echo [3/3] Creation du fichier .env a partir de .env.example...
copy /Y ".env.example" ".env" >nul
if errorlevel 1 goto :env_copy_error

echo.
echo ============================================================
echo   Installation terminee !
echo ============================================================
echo.
echo Le Bloc-notes va ouvrir le fichier ".env".
echo 1. Collez votre cle API apres : GEMINI_API_KEY=
echo 2. Enregistrez avec Ctrl+S puis fermez le Bloc-notes.
echo 3. Double-cliquez sur "start.bat" pour lancer l'assistant.
echo.
start "" notepad.exe ".env"
pause
exit /b 0

:env_exists
echo [3/3] Le fichier .env existe deja, il a ete conserve tel quel.
echo.
echo ============================================================
echo   Installation terminee !
echo ============================================================
echo.
echo Double-cliquez sur "start.bat" pour lancer l'assistant.
echo.
pause
exit /b 0

:missing_files
echo [ERREUR] Fichiers du projet introuvables (requirements.txt / .env.example).
echo.
echo Si vous avez telecharge le projet en fichier ZIP, faites d'abord :
echo Clic droit sur le ZIP -^> "Extraire tout...", puis lancez install.bat
echo depuis le dossier extrait.
echo.
pause
exit /b 1

:venv_error
echo.
echo [ERREUR] Impossible de creer l'environnement virtuel .venv.
echo Verifiez que votre installation Python inclut bien le module venv.
echo.
pause
exit /b 1

:pip_error
echo.
echo [ERREUR] L'installation des dependances a echoue.
echo Verifiez votre connexion Internet puis relancez install.bat.
echo.
pause
exit /b 1

:env_copy_error
echo.
echo [ERREUR] Impossible de copier .env.example vers .env.
echo.
pause
exit /b 1

:check_python
set "CANDIDATE=%~1"
set "CANDIDATE_ARG=%~2"
if "%CANDIDATE%"=="" exit /b 1
if not "%CANDIDATE%"=="python" if not "%CANDIDATE%"=="py" if not exist "%CANDIDATE%" exit /b 1
if "%CANDIDATE_ARG%"=="" goto :check_python_noarg
call "%CANDIDATE%" %CANDIDATE_ARG% -c "import sys; raise SystemExit(0 if sys.version_info.major == 3 and sys.version_info.minor in range(10, 100) else 1)" >nul 2>&1
goto :check_python_result

:check_python_noarg
call "%CANDIDATE%" -c "import sys; raise SystemExit(0 if sys.version_info.major == 3 and sys.version_info.minor in range(10, 100) else 1)" >nul 2>&1

:check_python_result
if errorlevel 1 exit /b 1
set "PYTHON_BIN=%CANDIDATE%"
set "PYTHON_ARG=%CANDIDATE_ARG%"
set "PYTHON_OK=1"
exit /b 0
