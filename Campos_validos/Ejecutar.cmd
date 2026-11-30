@echo off
setlocal
pushd "%~dp0.."
docker compose -p t3rtmp up -d --build
if errorlevel 1 (
    popd
    exit /b 1
)
docker compose -p t3rtmp exec -T cliente python /lab/Campos_validos/casos.py
set "ESTADO=%errorlevel%"
docker compose -p t3rtmp down
popd
exit /b %ESTADO%
