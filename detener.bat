@echo off
setlocal
set "PY=C:\Users\roman\AppData\Local\Programs\Python\Python312\python.exe"
if not exist "%PY%" set "PY=py -3"
%PY% "%~dp0voz_cli.py" salir
