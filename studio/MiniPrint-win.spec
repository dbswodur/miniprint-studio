# -*- mode: python ; coding: utf-8 -*-
# MiniPrint Studio — app Windows (carpeta, no un solo exe):
# dist\MiniPrintStudio\MiniPrintStudio.exe. El PC destino NO necesita Python.
# Se compila EN Windows: build-win.bat lo hace todo.
import os

ROOT = SPECPATH

a = Analysis(
    [os.path.join(ROOT, 'app.py')],
    pathex=[ROOT, os.path.join(ROOT, '..')],
    binaries=[],
    datas=[
        (os.path.join(ROOT, 'templates'), 'templates'),
        (os.path.join(ROOT, '..', 'scripts'), 'scripts'),
    ],
    hiddenimports=['webview', 'certifi', 'bleak', 'PIL', 'mx10',
                   'imprimir_nota', 'tkinter', 'tkinter.filedialog'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='MiniPrintStudio',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=os.path.join(ROOT, 'assets', 'icon.ico'),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='MiniPrintStudio',
)
