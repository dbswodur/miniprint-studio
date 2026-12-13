"""Libreria MX10 (FunPrint 51 78): conexion, pre-print, raster A2, feed."""
import asyncio
import threading
from bleak import BleakScanner, BleakClient

MAC = "AA:BB:CC:DD:EE:FF"
AE01 = "0000ae01-0000-1000-8000-00805f9b34fb"
NOTIFS = [
    "0000ae02-0000-1000-8000-00805f9b34fb",
    "0000ae04-0000-1000-8000-00805f9b34fb",
    "0000ae05-0000-1000-8000-00805f9b34fb",
    "0000ae3c-0000-1000-8000-00805f9b34fb",
]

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
    def __init__(self, mac: str = MAC, verbose: bool = False, name: str | None = None, energy: int = 12000):
        self.mac = mac
        self.name_filter = (name or "").upper()
        self.energy = max(1000, min(20000, int(energy)))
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
            self._log(f"NOTIFY {tag}: {h}")
            if h.startswith("5178ae01010010"):
                self._can_write.clear()
            elif h.startswith("5178ae01010000"):
                self._can_write.set()
        return cb

    async def connect(self):
        print(f"Buscando BLE 15s (MAC={self.mac} name_filter={self.name_filter or 'MX10/FUNPRINT/PRINT'})...")
        devs = await BleakScanner.discover(timeout=15.0, return_adv=True)
        dev = None
        found = []
        for addr, (d, adv) in devs.items():
            adv_name = ""
            try:
                adv_name = adv.local_name or ""
            except Exception:
                pass
            name = d.name or adv_name or "(sin nombre)"
            found.append(f"{addr}  {name}")
            # 1) por MAC (Windows/Linux)
            if addr.upper() == self.mac.upper():
                dev = d
                print(f"Localizada por MAC: {addr} {name}")
                break
            # 2) por nombre (macOS no da MAC, da UUID)
            filt = self.name_filter
            upper_name = f"{name} {adv_name}".upper()
            if filt:
                if filt in upper_name or filt in addr.upper():
                    dev = d
                    print(f"Localizada por nombre: {addr} {name}")
                    break
            else:
                if any(k in upper_name for k in ("MX10", "FUNPRINT", "FUN_PRINT", "PRINT", "MPRINT", "IPRINT")):
                    dev = d
                    print(f"Localizada por nombre: {addr} {name}")
                    break
        if not dev:
            print(f"Dispositivos vistos ({len(found)}):")
            for f in found[:30]:
                print("  " + f)
            raise RuntimeError(
                f"Impresora {self.mac} no encontrada por BLE. "
                "En Mac no sale la MAC, sale un UUID: usa --name MX10 o el nombre que salga en scan.py. "
                "Revisa: 1) bateria+LED verde 2) app FunPrint cerrada 3) Bluetooth activado"
            )
        self._client = BleakClient(dev, timeout=30.0)
        await self._client.connect()
        for uuid in NOTIFS:
            try:
                await self._client.start_notify(uuid, self._notify(uuid[4:8]))
            except Exception:
                pass
        # pre-print (igual que la app)
        await self._write(frame(0xA8, bytes([0x00])) + frame(0xA3, bytes([0x00])))
        await asyncio.sleep(0.2)
        await self._write(frame(0xBB, bytes([0x01])))
        await asyncio.sleep(0.2)
        await self._write(frame(0xA4, bytes([0x33])))                       # calidad
        await self._write(frame(0xA6, bytes.fromhex("AA551738445F5F5F44382C")))  # lattice
        await self._write(frame(0xAF, self.energy.to_bytes(2, "little")))  # energia
        await self._write(frame(0xBE, bytes([0x00])))                        # modo imagen
        await asyncio.sleep(0.2)

    async def _write(self, data: bytes):
        await self._can_write.wait()
        await self._client.write_gatt_char(AE01, data, response=False)

    async def print_rows(self, rows: list, pace: float = 0.01):
        """rows: lista de bytes de 48 bytes (1=negro). pace extra además del control de flujo."""
        for i, row in enumerate(rows):
            assert len(row) == 48, f"fila {i}: {len(row)} bytes"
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


class PersistentMX10:
    """Conexion BLE persistente en su propio event-loop (hilo dedicado).

    Evita el scan de 15 s + handshake en cada impresion: se conecta una vez
    y reutiliza el BleakClient. Si la impresora se duerme, is_alive() da
    False y hay que reconectar (el Studio lo hace solo al imprimir).
    """

    def __init__(self):
        self._loop = None
        self._thread = None
        self._mx = None
        self.mac = ""
        self.name = ""
        self.energy = 12000
        self.connected_since = None
        self._lock = threading.Lock()

    def _ensure_loop(self):
        if self._loop is not None and not self._loop.is_closed():
            return
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._loop.run_forever,
                                        daemon=True)
        self._thread.start()

    def _submit(self, coro, timeout=180):
        fut = asyncio.run_coroutine_threadsafe(coro, self._loop)
        return fut.result(timeout=timeout)

    def connect(self, mac: str = MAC, name: str = "",
                energy: int = 12000, verbose: bool = False) -> str:
        """Bloquea hasta conectar (scan 15 s + handshake). Devuelve descripcion."""
        with self._lock:
            self._ensure_loop()

            async def _c():
                mx = MX10(mac=mac or MAC, name=name or "",
                          energy=energy, verbose=verbose)
                await mx.connect()
                return mx

            import time as _t
            self._mx = self._submit(_c())
            self.mac = mac or MAC
            self.name = name or ""
            self.energy = self._mx.energy
            self.connected_since = _t.time()
            return f"{self.mac} {self.name}".strip()

    def is_alive(self) -> bool:
        try:
            return bool(self._mx and self._mx._client
                        and self._mx._client.is_connected)
        except Exception:
            return False

    def set_energy(self, energy: int):
        energy = max(1000, min(20000, int(energy)))
        with self._lock:
            if not self.is_alive():
                raise RuntimeError("sin conexion persistente")
            if energy == self.energy:
                return

            async def _e():
                await self._mx._write(frame(0xAF, energy.to_bytes(2, "little")))

            self._submit(_e())
            self.energy = energy

    def print_rows(self, rows: list, pace: float = 0.01,
                    progress=None, copies: int = 1):
        total = len(rows) * max(1, copies)

        async def _p():
            n = 0
            for _ in range(max(1, copies)):
                for row in rows:
                    assert len(row) == 48
                    await self._mx._write(frame(0xA2, bytes(row)))
                    if pace > 0:
                        await asyncio.sleep(pace)
                    n += 1
                    if progress and n % 25 == 0:
                        progress(n, total)
            if progress:
                progress(total, total)

        with self._lock:
            if not self.is_alive():
                raise RuntimeError("conexion perdida (¿impresora dormida?)")
            self._submit(_p(), timeout=600)

    def feed(self, lines: int = 40):
        with self._lock:
            if not self.is_alive():
                raise RuntimeError("sin conexion persistente")
            self._submit(self._mx.feed(lines))

    def finish(self, burn: float = 4.0):
        with self._lock:
            if not self.is_alive():
                return
            self._submit(self._mx.finish(burn))

    def disconnect(self):
        with self._lock:
            if self._mx is not None:
                try:
                    self._submit(self._mx.disconnect())
                except Exception:
                    pass
                self._mx = None
            self.mac = ""
            self.name = ""
            self.connected_since = None
