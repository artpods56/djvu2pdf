@echo off
REM Build script for DJVU to PDF Converter on Windows
REM This script installs dependencies and builds the Windows executable

echo ========================================
echo DJVU to PDF Converter - Windows Build
echo ========================================
echo.

REM Check if running in administrator mode
net session >nul 2>&1
if %errorLevel% == 0 (
    echo Running with administrator privileges...
) else (
    echo WARNING: Not running as administrator. Chocolatey installation may fail.
    echo Please run this script as Administrator if you haven't installed dependencies yet.
    echo.
)

REM Step 1: Install Chocolatey (if not installed)
echo Step 1: Checking for Chocolatey...
where choco >nul 2>&1
if %errorLevel% == 0 (
    echo Chocolatey is already installed.
) else (
    echo Installing Chocolatey...
    @"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -InputFormat None -ExecutionPolicy Bypass -Command "[System.Net.ServicePointManager]::SecurityProtocol = 3072; iex ((New-Object System.Net.WebClient).DownloadString('https://community.chocolatey.org/install.ps1'))" && SET "PATH=%PATH%;%ALLUSERSPROFILE%\chocolatey\bin"
)
echo.

REM Step 2: Install pkg-config
echo Step 2: Installing pkg-config...
choco install pkgconfig -y
echo.

REM Step 3: Install DjVuLibre
echo Step 3: Installing DjVuLibre...
choco install djvu-libre -y
echo.

REM Step 4: Refresh environment variables
echo Step 4: Refreshing environment...
call refreshenv
echo.

REM Step 5: Install uv (if not installed)
echo Step 5: Checking for uv...
where uv >nul 2>&1
if %errorLevel% == 0 (
    echo uv is already installed.
) else (
    echo Installing uv...
    powershell -Command "irm https://astral.sh/uv/install.ps1 | iex"
    set "PATH=%USERPROFILE%\.cargo\bin;%PATH%"
)
echo.

REM Step 6: Find and set PKG_CONFIG_PATH
echo Step 6: Configuring PKG_CONFIG_PATH...
for /r "C:\Program Files (x86)" %%i in (ddjvuapi.pc) do (
    set "PKG_CONFIG_PATH=%%~dpi"
    goto :found
)
for /r "C:\Program Files" %%i in (ddjvuapi.pc) do (
    set "PKG_CONFIG_PATH=%%~dpi"
    goto :found
)
echo ERROR: ddjvuapi.pc not found! DjVuLibre may not be installed correctly.
pause
exit /b 1

:found
echo Found ddjvuapi.pc at: %PKG_CONFIG_PATH%
echo.

REM Step 7: Create virtual environment
echo Step 7: Creating virtual environment...
if exist ".venv" (
    echo Virtual environment already exists.
) else (
    uv venv
)
echo.

REM Step 8: Install Python dependencies
echo Step 8: Installing Python dependencies...
call .venv\Scripts\activate.bat
uv sync
echo.

REM Step 9: Create __init__.py if missing
echo Step 9: Checking for __init__.py...
if not exist "src\djvu2pdf\__init__.py" (
    echo Creating __init__.py...
    type nul > src\djvu2pdf\__init__.py
)
echo.

REM Step 10: Build executable with PyInstaller
echo Step 10: Building Windows executable...
pyinstaller ^
    --onedir ^
    --windowed ^
    --name "DJVU-to-PDF" ^
    --add-data "src/djvu2pdf/core.py;." ^
    --hidden-import "queue" ^
    --hidden-import "threading" ^
    --hidden-import "djvu.decode" ^
    --hidden-import "djvu.sexpr" ^
    --hidden-import "djvu.const" ^
    --hidden-import "PIL._tkinter_finder" ^
    --collect-all "djvu" ^
    --collect-all "PIL" ^
    src/djvu2pdf/app.py

if %errorLevel% == 0 (
    echo.
    echo ========================================
    echo Build successful!
    echo ========================================
    echo Executable location: dist\DJVU-to-PDF\DJVU-to-PDF.exe
    echo.
    echo You can now run the application from the dist folder.
) else (
    echo.
    echo ========================================
    echo Build FAILED!
    echo ========================================
    echo Please check the error messages above.
)
echo.
pause