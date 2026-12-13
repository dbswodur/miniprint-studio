#!/usr/bin/env python3
"""Ejemplo de script de impresion para MiniPrint Simple + MX10.

La app genera un PNG en blanco y negro del ancho del papel (384 px para
58 mm, 576 px para 80 mm) y llama a tu script asi:

    python3 tu_script.py --mac XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX --image /tmp/miniprint_123.png

Tu ID largo es normal en Mac: es como macOS nombra a tu MX10 por
Bluetooth (UUID), no una MAC clasica AA:BB:CC:DD:EE:FF. Se pasa tal cual
con --mac. Si tu script pide otro nombre de argumento, cambia el
"Comando para imprimir" en la app (acepta {script}, {mac} y {imagen}).

Requisitos previos en tu Mac:
    pip install pillow bleak

Prueba sin imprimir:
    python3 ejemplo_imprimir.py --mac XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX --image prueba.png --dry-run

Abajo hay una plantilla BLE generica con `bleak`. Cambia el UUID de
escritura por el de tu MX10 (lo ves en tu script actual print_5178.py).
"""
import argparse
import sys


def main() -> int:
    p = argparse.ArgumentParser(description="Envia un PNG B/N a la MX10")
    p.add_argument("--mac", required=True, help="MAC o UUID Bluetooth, p. ej. XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX")
    p.add_argument("--image", required=True, help="PNG en blanco y negro ya listo para el papel")
    p.add_argument("--dry-run", action="store_true", help="Solo muestra que haria, sin conectar")
    args = p.parse_args()

    print(f"ID impresora MX10: {args.mac}")
    print(f"Imagen: {args.image}")

    try:
        from PIL import Image
    except ImportError:
        print("Falta Pillow: pip install pillow")
        return 1

    img = Image.open(args.image).convert("L")
    print(f"Tamanio: {img.width} x {img.height} px")

    if args.dry_run:
        print("Prueba OK: imagen lista. Quita --dry-run para imprimir de verdad.")
        return 0

    # --- Ejemplo BLE generico (cambia UUID por el de tu MX10) ---
    # Descomenta y pon el UUID de escritura de tu script actual:
    #
    # import asyncio
    # from bleak import BleakClient
    # UUID_ESCRITURA = "0000ff01-0000-1000-8000-00805f9b34fb"  # <-- cambia esto
    #
    # async def enviar():
    #     px = img.load()
    #     ancho = img.width
    #     # ESC/POS raster: GS v 0 (0x1D 0x76 0x30 0x00)
    #     datos = bytearray(b"\x1d\x76\x30\x00")
    #     w_bytes = (ancho + 7) // 8
    #     h = img.height
    #     datos += w_bytes.to_bytes(2, "little") + h.to_bytes(2, "little")
    #     for y in range(h):
    #         for xb in range(w_bytes):
    #             b = 0
    #             for bit in range(8):
    #                 x = xb * 8 + bit
    #                 if x < ancho and px[x, y] < 128:
    #                     b |= 1 << (7 - bit)
    #             datos.append(b)
    #     datos += b"\n\n\n"  # avanza papel
    #     async with BleakClient(args.mac) as c:
    #         # Enviar en trozos de 180 bytes (limite BLE tipico)
    #         for i in range(0, len(datos), 180):
    #             await c.write_gatt_char(UUID_ESCRITURA, bytes(datos[i:i+180]))
    #     print("Enviado a la MX10.")
    #
    # asyncio.run(enviar())
    # return 0

    print("TODO: pega aqui tu codigo que conecta por Bluetooth y envia la imagen.")
    print("Si ves 'No module named bleak': pip install bleak")
    print("Consejo: prueba primero con --dry-run, luego sin el para imprimir.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
