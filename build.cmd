@echo off
setlocal EnableExtensions
rem ============================================================
rem  PurrRock site build for Windows
rem    build.cmd         build the site and copy it into the repo (nothing is deleted)
rem    build.cmd clean   same, but also removes old files from the repo (asks first)
rem  Put this file into D:\purrrock-site
rem ============================================================
set "ROOT=D:\purrrock-site"
set "REPO=D:\purrrock.github.io"
set "TOOLS=%ROOT%\tools"
set "BUILD=%ROOT%\build"
set "RC=0"
set "INTERACTIVE="
echo %cmdcmdline% | findstr /i /c:"build.cmd" >nul && set "INTERACTIVE=1"
set "MODE=copy"
if /i "%~1"=="clean" set "MODE=clean"

if not exist "%TOOLS%\build.py" echo ERROR: %TOOLS%\build.py not found & goto :fail
if not exist "%REPO%\music" echo ERROR: %REPO%\music not found & goto :fail

set "PY="
py -3 --version >nul 2>&1 && set "PY=py -3"
if not defined PY python --version >nul 2>&1 && set "PY=python"
if not defined PY echo ERROR: Python 3 not found. Install it from python.org and tick "Add to PATH" & goto :fail

%PY% -c "import PIL" >nul 2>&1
if errorlevel 1 echo Installing Pillow... & %PY% -m pip install pillow
%PY% -c "import PIL" >nul 2>&1
if errorlevel 1 echo ERROR: could not install Pillow & goto :fail

echo.
echo === Building site into %BUILD% ===
set "MUSIC_DIR=%REPO%\music"
set "OUT=%BUILD%"
%PY% "%TOOLS%\build.py"
if errorlevel 1 goto :fail
if not exist "%BUILD%\index.html" echo ERROR: build produced no index.html & goto :fail

echo.
echo === Checking site ===
%PY% "%TOOLS%\check.py" "%BUILD%" "%REPO%\music"

if "%MODE%"=="clean" goto :confirm
goto :sync

:confirm
echo.
echo CLEAN mode: files in %REPO% that are not part of the new site will be DELETED.
echo Kept untouched: .git  .github  music  README.md  .gitignore  LICENSE
set /p "ANS=Type YES to continue: "
if /i not "%ANS%"=="YES" echo Cancelled. Nothing was copied. & goto :exit

:sync
echo.
echo === Copying into %REPO% ===
if "%MODE%"=="clean" goto :mirror
robocopy "%BUILD%" "%REPO%" /E /XD .git music /NFL /NDL /NJH /NP
goto :copied
:mirror
robocopy "%BUILD%" "%REPO%" /MIR /XD .git .github music /XF README.md .gitignore LICENSE /NFL /NDL /NJH /NP
:copied
if errorlevel 8 echo ERROR: copy failed & goto :fail

echo.
where git >nul 2>&1 && git -C "%REPO%" status --short
echo.
echo DONE. Review the changes, then in %REPO% run:
echo     git add -A
echo     git commit -m "Update site"
echo     git push
goto :exit

:fail
echo.
echo FAILED. See messages above.
set "RC=1"

:exit
if defined INTERACTIVE pause
endlocal & exit /b %RC%
