@echo off
setlocal EnableExtensions

title Empaquetar UniMarket para otra computadora

set "ROOT=%~dp0"
set "STAGE=%ROOT%Entrega_UniMarket_v2"
set "ZIP=%ROOT%UniMarket_v2_Entrega.zip"
set "PG_BIN=C:\Program Files\PostgreSQL\18\bin"
set "PG_DUMP=pg_dump"

if exist "%PG_BIN%\pg_dump.exe" set "PG_DUMP=%PG_BIN%\pg_dump.exe"

echo ============================================================
echo  UNIMARKET - CREANDO PAQUETE PARA OTRA COMPUTADORA
echo ============================================================
echo.
echo Carpeta del proyecto: %ROOT%
echo.

if not exist "%PG_DUMP%" (
    where pg_dump >nul 2>&1
    if errorlevel 1 (
        echo ERROR: No se encontro pg_dump.
        echo Instala PostgreSQL o agrega su carpeta bin al PATH.
        pause
        exit /b 1
    )
    set "PG_DUMP=pg_dump"
)

echo Limpiando paquete anterior...
if exist "%STAGE%" rmdir /s /q "%STAGE%"
if exist "%ZIP%" del /q "%ZIP%"
mkdir "%STAGE%"
mkdir "%STAGE%\basedatos"

echo Copiando archivos del proyecto...
robocopy "%ROOT%." "%STAGE%" /E /XD .venv __pycache__ .git Entrega_UniMarket_v2 /XF *.pyc UniMarket_v2_Entrega.zip /NFL /NDL /NJH /NJS /NP >nul
if errorlevel 8 (
    echo ERROR: No se pudieron copiar los archivos.
    pause
    exit /b 1
)

echo Exportando base de datos unimarket_v2...
if not defined PGPASSWORD set /p "PGPASSWORD=Contrasena del usuario postgres: "
if not defined PGPASSWORD (
    echo ERROR: Debes escribir la contrasena del usuario postgres.
    pause
    exit /b 1
)
"%PG_DUMP%" -h 127.0.0.1 -p 5432 -U postgres -d unimarket_v2 --no-owner --no-privileges -F c -f "%STAGE%\basedatos\unimarket_v2.dump"
if errorlevel 1 (
    echo ERROR: No se pudo exportar la base de datos.
    echo Verifica que PostgreSQL este encendido y que la base se llame unimarket_v2.
    pause
    exit /b 1
)

(
echo UNIMARKET - PAQUETE PARA OTRA COMPUTADORA
echo.
echo CONTENIDO
echo  - Proyecto completo de Django
echo  - Respaldo de PostgreSQL: basedatos\unimarket_v2.dump
echo  - requirements.txt
echo.
echo INSTALACION EN LA OTRA LAPTOP
echo  1. Instala Python 3.13 o superior.
echo  2. Instala PostgreSQL 18.
echo  3. Descomprime este ZIP.
echo  4. Ejecuta instalar_en_otra_pc.bat
echo  5. Cuando pida la contrasena de postgres, escribe la que
echo     hayas puesto al instalar PostgreSQL en esa laptop.
echo.
echo CUENTAS DE LA APLICACION
echo  - Admin: admin / admin123
echo  - Comprador: alejandro / unimarket123
echo  - Vendedor: daniel / unimarket123
echo.
echo IMPORTANTE
echo  - La base de datos se restaura desde basedatos\unimarket_v2.dump.
echo  - El archivo config\db_config.bat se crea solo al instalar.
echo  - No necesitas copiar la carpeta .venv.
echo ============================================================
) > "%STAGE%\LEEME.txt"

echo Comprimiendo paquete...
powershell -NoProfile -ExecutionPolicy Bypass -Command "Compress-Archive -Path '%STAGE%\*' -DestinationPath '%ZIP%' -Force"
if errorlevel 1 (
    echo ERROR: No se pudo crear el ZIP.
    pause
    exit /b 1
)

echo.
echo ============================================================
echo  LISTO
echo ============================================================
echo Paquete: %ZIP%
echo.
echo Copia ese ZIP a la otra laptop y ejecuta:
echo   instalar_en_otra_pc.bat
echo.
pause
