#!/bin/bash
# Compila MiniPrint Studio.app (onedir) + permisos Bluetooth + firma ad-hoc.
# Uso: ./build-mac.sh
set -e
cd "$(dirname "$0")"
python3 -m PyInstaller MiniPrint.spec --noconfirm
APP="dist/MiniPrint Studio.app"
PLIST="$APP/Contents/Info.plist"
python3 - "$PLIST" <<'EOF'
import plistlib, sys
p = sys.argv[1]
with open(p, 'rb') as f: d = plistlib.load(f)
d['NSBluetoothAlwaysUsageDescription'] = (
    'MiniPrint Studio necesita Bluetooth para imprimir en tu impresora '
    'térmica MX10 por BLE.')
d['NSBluetoothPeripheralUsageDescription'] = (
    'MiniPrint Studio necesita Bluetooth para conectar a tu impresora MX10.')
with open(p, 'wb') as f: plistlib.dump(d, f)
print("plist bluetooth ok")
EOF
codesign --force --deep --entitlements entitlements.plist -s - "$APP"
/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister -f "$APP" 2>/dev/null || true
echo "BUILD OK: $APP"
