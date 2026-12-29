@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title Sincronizacao de Memorias via USB

set "ADB_EXE=adb"
where adb >nul 2>&1
if errorlevel 1 (
    set "ADB_EXE=%~dp0adb_tools\platform-tools\adb.exe"
)

if not exist "%ADB_EXE%" (
    echo Baixando Google Platform Tools (ADB)...
    powershell -NoProfile -ExecutionPolicy Bypass -Command "Invoke-WebRequest -Uri 'https://dl.google.com/android/repository/platform-tools-latest-windows.zip' -OutFile 'platform-tools.zip'"
    powershell -NoProfile -ExecutionPolicy Bypass -Command "Expand-Archive -Path 'platform-tools.zip' -DestinationPath 'adb_tools' -Force"
    del /f /q "platform-tools.zip" >nul 2>&1
)

"%ADB_EXE%" start-server >nul 2>&1
"%ADB_EXE%" reverse tcp:8000 tcp:8000
if errorlevel 1 (
    echo [ERRO] Celular nao reconhecido. Ative Depuracao USB e aceite na tela do Android.
    pause
    exit /b 1
)

echo.
echo ========================================================
echo  PONTE USB PRONTA PARA RECEBER MEMORIAS!
echo  Agora toque no botao "Enviar pro PC (USB)" no celular.
echo ========================================================
pause
exit /b 0
