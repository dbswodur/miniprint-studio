#!/usr/bin/env python3
"""Puente MiniPrint Simple -> MX10 (compatible Python 3.9 en Mac).

Tu script `imprimir_nota.py` imprime TEXTO:
    python imprimir_nota.py "hola" [--mac ...]

La app MiniPrint en cambio genera una imagen PNG en blanco y negro
(lo que ves en "Vista previa") y la llama asi:

    python3 {script} --mac {mac} --image {imagen}

Este archivo es ese puente: acepta --mac y --image (lo que pide la app)
y por dentro usa el mismo protocolo de tu MX10 (51 78 por BLE,
igual que tu mx10.py / imprimir_nota.py). No necesita nada de fuera.

En Mac el ID es un UUID largo (XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX...): se pasa tal cual con --mac.
Si no la encuentra, prueba agregando --name MX10.

Instalacion en tu Mac (solo una vez):
    python3 -m pip install --user pillow bleak
Si usas Homebrew:
    brew install python
    python3 -m pip install pillow bleak

Pruebas sin gastar papel:
    python3 imprimir_imagen.py --mac TU_ID --image nota.png --dry-run
    python3 imprimir_imagen.py --check
"""
import argparse
import asyncio
import os
import sys
from typing import Optional

WIDTH = 384  # puntos de la MX10 (48 bytes por fila)

AE01 = "0000ae01-0000-1000-8000-00805f9b34fb"
NOTIFS = [
    "0000ae02-0000-1000-8000-00805f9b34fb",
    "0000ae04-0000-1000-8000-00805f9b34fb",
    "0000ae05-0000-1000-8000-00805f9b34fb",
    "0000ae3c-0000-1000-8000-00805f9b34fb",
]

MENSAJE_BLEAK = """Falta el modulo 'bleak' (Bluetooth).

Instalalo en tu Mac con:
    python3 -m pip install --user pillow bleak

Si dice 'externally-managed' o usas Homebrew:
    python3 -m pip install --break-system-packages pillow bleak
    # o crea un entorno:
    python3 -m venv ~/miniprint-env
    ~/miniprint-env/bin/pip install pillow bleak
    # y en la app cambia el comando a: ~/miniprint-env/bin/python {script} --mac {mac} --image {imagen}

Luego prueba sin gastar papel:
    python3 {script} --mac TU_ID --image nota.png --dry-run
""".strip()


def crc8_smbus(data: bytes) -> int:
    crc = 0
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = ((crc << 1) ^ 0x07) & 0xFF if crc & 0x80 else (crc << 1) & 0xFF
    return crc


def frame(cmd: int, payload: bytes) -> bytes:
    p = bytes(payload)
    return bytes([0x51, 0x78, cmd, 0x00, len(p) & 0xFF, (len(p) >> 8) & 0xFF]) + p + bytes([crc8_smbus(p), 0xFF])


class MX10:
    """Conexion BLE a la MX10 (mismo protocolo que tu mx10.py)."""

    def __init__(self, mac: str = "", verbose: bool = False, name: Optional[str] = None):
        self.mac = mac
        self.name_filter = (name or "").upper()
        self.verbose = verbose
        self._client = None
        self._can_write = asyncio.Event()
        self._can_write.set()

    def _log(self, *a):
        if self.verbose:
            print(*a)

    def _notify(self, tag):
        def cb(sender, data):
            h = bytes(data).hex()
            self._log("NOTIFY {}: {}".format(tag, h))
            if h.startswith("5178ae01010010"):
                self._can_write.clear()
            elif h.startswith("5178ae01010000"):
                self._can_write.set()

        return cb

    async def connect(self):
        try:
            from bleak import BleakScanner, BleakClient
        except ImportError:
            print(MENSAJE_BLEAK, file=sys.stderr)
            raise RuntimeError("Falta 'bleak'. Instala con: python3 -m pip install --user pillow bleak")

        print("Buscando BLE 15s (ID={} filtro={})...".format(
            self.mac, self.name_filter or "MX10/FUNPRINT/PRINT"))
        try:
            devs = await BleakScanner.discover(timeout=15.0, return_adv=True)
        except Exception as e:
            raise RuntimeError(
                "No se pudo usar Bluetooth en este Mac ({}). ".format(e)
                + "Revisa: Bluetooth activado, permiso de Bluetooth para la Terminal, "
                "impresora encendida con LED verde y app FunPrint del movil cerrada."
            )
        dev = None
        found = []
        for addr, pair in devs.items():
            d, adv = pair
            adv_name = ""
            try:
                adv_name = adv.local_name or ""
            except Exception:
                pass
            name = d.name or adv_name or "(sin nombre)"
            found.append("{}  {}".format(addr, name))
            if addr.upper() == self.mac.upper():
                dev = d
                print("Localizada por ID: {} {}".format(addr, name))
                break
            filt = self.name_filter
            upper_name = "{} {}".format(name, adv_name).upper()
            if filt:
                if filt in upper_name or filt in addr.upper():
                    dev = d
                    print("Localizada por nombre: {} {}".format(addr, name))
                    break
            else:
                if any(k in upper_name for k in ("MX10", "FUNPRINT", "FUN_PRINT", "PRINT", "MPRINT", "IPRINT")):
                    dev = d
                    print("Localizada por nombre: {} {}".format(addr, name))
                    break
        if not dev:
            print("Aparatos vistos ({}):".format(len(found)))
            for f in found[:30]:
                print("  " + f)
            raise RuntimeError(
                "Impresora {} no encontrada. ".format(self.mac)
                + "En Mac revisa: 1) bateria + LED verde 2) app FunPrint cerrada 3) Bluetooth activado. "
                "Prueba con --name MX10."
            )
        self._client = BleakClient(dev, timeout=30.0)
        await self._client.connect()
        for uuid in NOTIFS:
            try:
                await self._client.start_notify(uuid, self._notify(uuid[4:8]))
            except Exception:
                pass
        await self._write(frame(0xA8, bytes([0x00])) + frame(0xA3, bytes([0x00])))
        await asyncio.sleep(0.2)
        await self._write(frame(0xBB, bytes([0x01])))
        await asyncio.sleep(0.2)
        await self._write(frame(0xA4, bytes([0x33])))
        await self._write(frame(0xA6, bytes.fromhex("AA551738445F5F5F44382C")))
        await self._write(frame(0xAF, bytes([0xE0, 0x2E])))
        await self._write(frame(0xBE, bytes([0x00])))
        await asyncio.sleep(0.2)

    async def _write(self, data: bytes):
        await self._can_write.wait()
        await self._client.write_gatt_char(AE01, data, response=False)

    async def print_rows(self, rows: list, pace: float = 0.01):
        for i, row in enumerate(rows):
            assert len(row) == 48, "fila {}: {} bytes".format(i, len(row))
            await self._write(frame(0xA2, bytes(row)))
            if pace > 0:
                await asyncio.sleep(pace)

    async def feed(self, lines: int = 40, pace: float = 0.005):
        for _ in range(lines):
            await self._write(frame(0xA2, bytes(48)))
            if pace > 0:
                await asyncio.sleep(pace)
        await self._write(frame(0xBD, bytes([lines & 0xFF])))
        await self._write(frame(0xA1, bytes([0x30, 0x00])))

    async def finish(self, burn: float = 4.0):
        await asyncio.sleep(burn)

    async def disconnect(self):
        if self._client:
            try:
                for uuid in NOTIFS:
                    try:
                        await self._client.stop_notify(uuid)
                    except Exception:
                        pass
            finally:
                await self._client.disconnect()
                self._client = None


def png_a_filas(ruta: str, lsb: bool = True) -> list:
    """Convierte el PNG de la app en filas de 48 bytes (1 = negro)."""
    try:
        from PIL import Image
    except ImportError:
        print("Falta 'pillow'. Instala con: python3 -m pip install --user pillow bleak", file=sys.stderr)
        raise RuntimeError("Falta 'pillow'. Instala con: python3 -m pip install --user pillow bleak")
    if not os.path.exists(ruta):
        raise RuntimeError("No encuentro la imagen: {}".format(ruta))

    img = Image.open(ruta).convert("L")
    # La app genera 384 px (58 mm) o 576 px (80 mm). La MX10 usa 384.
    if img.width != WIDTH:
        alto = round(img.height * WIDTH / max(1, img.width))
        alto = max(1, min(alto, 2500))
        img = img.resize((WIDTH, alto))
    px = img.load()
    rows = []
    for yy in range(img.height):
        row = bytearray(48)
        for xx in range(WIDTH):
            if px[xx, yy] < 128:
                if lsb:
                    row[xx // 8] |= 1 << (xx % 8)
                else:
                    row[xx // 8] |= 1 << (7 - (xx % 8))
        rows.append(bytes(row))
    return rows


def revisar_dependencias() -> int:
    ok_pillow = False
    ok_bleak = False
    try:
        import PIL  # noqa: F401
        ok_pillow = True
        print("pillow: OK ({})".format(PIL.__version__))
    except Exception:
        print("pillow: FALTA -> python3 -m pip install --user pillow")
    try:
        import bleak  # noqa: F401
        ok_bleak = True
        print("bleak: OK")
    except Exception:
        print("bleak: FALTA -> python3 -m pip install --user bleak")
    if ok_pillow and ok_bleak:
        print("Todo listo para imprimir.")
        return 0
    print("Instala lo que falta y prueba con --dry-run.")
    return 1


async def enviar(args) -> int:
    rows = png_a_filas(args.image, lsb=args.lsb)
    print("Imagen: {} -> {} filas de 48 bytes".format(args.image, len(rows)))
    if args.dry_run:
        print("Prueba OK: imagen lista. Quita --dry-run para imprimir de verdad.")
        return 0
    p = MX10(mac=args.mac, name=args.name, verbose=args.verbose)
    try:
        await p.connect()
        print("Conectada, imprimiendo...")
        await p.print_rows(rows, pace=args.pace)
        await p.feed(args.feed)
        await p.finish()
        print("Impresion OK: revisa el papel.")
    finally:
        await p.disconnect()
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Envia el PNG de MiniPrint a la MX10")
    ap.add_argument("--mac", required=False, default="", help="UUID en Mac (XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX...) o MAC en Windows")
    ap.add_argument("--image", required=False, default="", help="PNG en blanco y negro que genera la app")
    ap.add_argument("--name", default="", help="Filtro por nombre BLE (en Mac prueba con MX10)")
    ap.add_argument("--feed", type=int, default=40, help="Lineas en blanco al final")
    ap.add_argument("--pace", type=float, default=0.01, help="Pausa entre filas (0 para ir a tope)")
    ap.add_argument("--dry-run", action="store_true", help="Solo revisa la imagen, sin conectar")
    ap.add_argument("--check", action="store_true", help="Revisa si pillow y bleak estan instalados")
    ap.add_argument("--lsb", dest="lsb", action="store_true", default=True, help="Orden de bits de tu MX10")
    ap.add_argument("--msb", dest="lsb", action="store_false", help="Si sale en espejo, usa --msb")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()
    if args.check:
        return revisar_dependencias()
    if not args.mac:
        print("Falta --mac. Ejemplo: --mac XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX", file=sys.stderr)
        return 2
    if not args.image:
        print("Falta --image. Ejemplo: --image nota.png", file=sys.stderr)
        return 2
    try:
        return asyncio.run(enviar(args))
    except RuntimeError as e:
        print("Error: {}".format(e), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
