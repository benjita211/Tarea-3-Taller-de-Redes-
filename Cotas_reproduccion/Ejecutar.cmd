@echo off
setlocal
pushd "%~dp0.."
docker compose -p t3rtmp up -d --build
if errorlevel 1 (
    popd
    exit /b 1
)
docker compose -p t3rtmp exec -T cliente python /lab/Cotas_reproduccion/barrido.py --ventana 15 --retardo 0,50,150,350,700 --perdida 0,1,3,7,15
set "ESTADO=%errorlevel%"
docker compose -p t3rtmp down
popd
exit /b %ESTADO%
