@echo off
echo =======================================================
echo Iniciando el Servidor de Gestion de Pedidos...
echo =======================================================
echo.
echo Presiona Ctrl+C en esta ventana para detener el servidor.
echo.

REM Ejecutamos uvicorn con reload usando el comando 'py'
py -m uvicorn app:app --reload --host 0.0.0.0 --port 8000

pause
