@echo off
setlocal
pushd "%~dp0.."
docker compose -p t3rtmp up -d --build
if errorlevel 1 (
    popd
    exit /b 1
)
docker compose -p t3rtmp exec -T cliente python /lab/Cotas_reproduccion/barrido.py --ventana 60 --retardo 0,700,1000,1500,2000 --perdida 0,15,25,35,50 --modo cotas60
set "ESTADO=%errorlevel%"
docker compose -p t3rtmp down
popd
exit /b %ESTADO%
