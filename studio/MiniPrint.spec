# -*- mode: python ; coding: utf-8 -*-
# MiniPrint Studio — app macOS (.app, onedir). Se compila en Mac: ./build-mac.sh
# La PC destino NO necesita Python.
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
    hiddenimports=['webview', 'certifi', 'bleak', 'PIL', 'mx10', 'imprimir_nota'],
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
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=True,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='MiniPrintStudio',
)
app = BUNDLE(
    coll,
    name='MiniPrint Studio.app',
    icon=os.path.join(ROOT, 'assets', 'icon.icns'),
    bundle_identifier='com.miniprint.studio',
    info_plist={
        'NSBluetoothAlwaysUsageDescription':
            'MiniPrint Studio necesita Bluetooth para imprimir en tu impresora térmica MX10 por BLE.',
        'NSBluetoothPeripheralUsageDescription':
            'MiniPrint Studio necesita Bluetooth para conectar a tu impresora MX10.',
    },
)
