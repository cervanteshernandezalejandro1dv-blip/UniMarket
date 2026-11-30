@echo off
setlocal EnableExtensions

title Instalar UniMarket

cd /d "%~dp0"
set "ROOT=%~dp0"

echo ============================================================
echo  UNIMARKET - INSTALACION EN ESTA COMPUTADORA
echo ============================================================
echo.

where python >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python no esta instalado o no esta en el PATH.
    echo Instala Python 3.13 o superior desde python.org y vuelve a ejecutar.
    pause
    exit /b 1
)

if not exist "%ROOT%.venv\Scripts\python.exe" (
    echo Creando entorno virtual...
    python -m venv "%ROOT%.venv"
    if errorlevel 1 (
        echo ERROR: No se pudo crear el entorno virtual.
        pause
        exit /b 1
    )
)

echo Instalando dependencias de Python...
"%ROOT%.venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r "%ROOT%requirements.txt"
if errorlevel 1 (
    echo ERROR: No se pudieron instalar las dependencias.
    pause
    exit /b 1
)

set "PGBIN="
if exist "C:\Program Files\PostgreSQL\18\bin\pg_restore.exe" set "PGBIN=C:\Program Files\PostgreSQL\18\bin"

if not defined PGBIN (
    for /d %%D in ("C:\Program Files\PostgreSQL\*") do (
        if exist "%%D\bin\pg_restore.exe" set "PGBIN=%%D\bin"
    )
)

if not defined PGBIN (
    where pg_restore >nul 2>&1
    if errorlevel 1 (
        echo ERROR: No se encontro PostgreSQL.
        echo Instala PostgreSQL 18 y asegurate de que psql y pg_restore esten disponibles.
        pause
        exit /b 1
    )
)

set "PSQL=psql"
set "PGRESTORE=pg_restore"
if defined PGBIN (
    set "PSQL=%PGBIN%\psql.exe"
    set "PGRESTORE=%PGBIN%\pg_restore.exe"
)

if not exist "%ROOT%basedatos\unimarket_v2.dump" (
    echo ERROR: No existe basedatos\unimarket_v2.dump
    echo El paquete esta incompleto.
    pause
    exit /b 1
)

set "DB_NAME=unimarket_v2"
set "DB_USER=postgres"
set "DB_HOST=127.0.0.1"
set "DB_PORT=5432"

set "DB_PASS="
set /p "DB_PASS=Contrasena del usuario postgres: "
if "%DB_PASS%"=="" (
    echo ERROR: Debes escribir la contrasena del usuario postgres.
    pause
    exit /b 1
)

set "PGPASSWORD=%DB_PASS%"

echo.
echo Probando conexion con PostgreSQL...
"%PSQL%" -h %DB_HOST% -p %DB_PORT% -U %DB_USER% -d postgres -c "SELECT 1;" >nul 2>&1
if errorlevel 1 (
    echo ERROR: No se pudo conectar a PostgreSQL.
    echo Revisa que el servicio este encendido y que la contrasena sea correcta.
    pause
    exit /b 1
)

echo Verificando si existe la base %DB_NAME%...
"%PSQL%" -h %DB_HOST% -p %DB_PORT% -U %DB_USER% -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='%DB_NAME%';" > "%TEMP%\um_db_exists.txt"
findstr "1" "%TEMP%\um_db_exists.txt" >nul
if not errorlevel 1 (
    echo.
    echo La base %DB_NAME% ya existe en esta computadora.
    choice /C SN /M "Deseas reemplazarla con la del paquete"
    if errorlevel 2 (
        echo Instalacion cancelada. No se modifico la base existente.
        pause
        exit /b 0
    )
) else (
    echo Creando base de datos %DB_NAME%...
    "%PSQL%" -h %DB_HOST% -p %DB_PORT% -U %DB_USER% -d postgres -c "CREATE DATABASE %DB_NAME%;"
    if errorlevel 1 (
        echo ERROR: No se pudo crear la base de datos.
        pause
        exit /b 1
    )
)

echo Restaurando datos de UniMarket...
"%PGRESTORE%" -h %DB_HOST% -p %DB_PORT% -U %DB_USER% -d %DB_NAME% --clean --if-exists --no-owner --no-privileges "%ROOT%basedatos\unimarket_v2.dump"
if errorlevel 1 (
    echo.
    echo ADVERTENCIA: pg_restore reporto errores. Revisa los mensajes de arriba.
    pause
)

echo Guardando configuracion de conexion...
(
    echo @echo off
    echo set "UM_DB_NAME=%DB_NAME%"
    echo set "UM_DB_USER=%DB_USER%"
    echo set "UM_DB_PASSWORD=%DB_PASS%"
    echo set "UM_DB_HOST=%DB_HOST%"
    echo set "UM_DB_PORT=%DB_PORT%"
) > "%ROOT%config\db_config.bat"

call "%ROOT%config\db_config.bat"

echo Aplicando migraciones...
pushd "%ROOT%config"
"..\.venv\Scripts\python.exe" manage.py migrate
if errorlevel 1 (
    echo ERROR: Fallaron las migraciones.
    popd
    pause
    exit /b 1
)
"..\.venv\Scripts\python.exe" manage.py check
popd

echo.
echo ============================================================
echo  INSTALACION TERMINADA
echo ============================================================
echo.
echo Puedes iniciar la aplicacion con:
echo   run.bat
echo.
choice /C SN /M "Deseas iniciar el servidor ahora"
if errorlevel 2 goto :fin
call "%ROOT%run.bat"

:fin
pause
