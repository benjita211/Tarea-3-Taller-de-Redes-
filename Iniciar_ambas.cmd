@echo off
call "%~dp0Campos_validos\Ejecutar.cmd" funciones
set "campos=%errorlevel%"
call "%~dp0Cotas_reproduccion\Ejecutar.cmd" metricas
echo Estado de campos: %campos%. Estado de cotas: %errorlevel%.
pause
