@echo off
rem Abre la app sin dejar una consola abierta. Usa la ruta de este archivo.
cd /d "%~dp0"
set "PY=pythonw"
where pythonw >nul 2>nul || set "PY=pyw"
where %PY% >nul 2>nul
if errorlevel 1 (
  echo Falta Python 3 para Windows. Instalalo desde python.org e intenta de nuevo.
  pause
  exit /b 1
)
start "" %PY% "%~dp0rgb_dock.pyw" %*
