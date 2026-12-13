@echo off
REM Compila MiniPrint Studio para Windows (carpeta dist\MiniPrintStudio).
REM El PC destino NO necesita Python. Uso: build-win.bat
cd /d %~dp0
python -m pip install pyinstaller pywebview certifi flask pillow bleak
python -m PyInstaller MiniPrint-win.spec --noconfirm
echo BUILD OK: dist\MiniPrintStudio\MiniPrintStudio.exe
pause
