"""Escaneo BLE para detectar la impresora MX10 (FunPrint)."""
import asyncio
from bleak import BleakScanner

async def main():
    print("Escaneando BLE 10s...")
    try:
        devices = await BleakScanner.discover(timeout=10.0, return_adv=True)
        is_dict = isinstance(devices, dict)
    except Exception:
        devices = await BleakScanner.discover(timeout=10.0)
        is_dict = False
    if not devices:
        print("No se detectaron dispositivos BLE.")
        print("Revisa: 1) Bluetooth activado 2) impresora encendida 3) permiso Bluetooth al Terminal")
        return
    if is_dict:
        for addr, (dev, adv) in devices.items():
            try:
                local = adv.local_name or ""
            except Exception:
                local = ""
            name = dev.name or local or "(sin nombre)"
            try:
                rssi = adv.rssi
            except Exception:
                rssi = getattr(dev, "rssi", "")
            print(f"{addr}  {name}  local={local}  RSSI={rssi}")
        print(f"\nTotal: {len(devices)} dispositivos")
    else:
        for dev in devices:
            print(f"{dev.address}  {dev.name or '(sin nombre)'}  RSSI={getattr(dev, 'rssi', '')}")
        print(f"\nTotal: {len(devices)} dispositivos")
    print("\nEn Mac la MAC no sale, usa: python3 imprimir_nota.py \"texto\" --name MX10")

asyncio.run(main())
