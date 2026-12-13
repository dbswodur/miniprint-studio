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

VECTORS = {
    "A8": (0xA8, bytes([0x00]), "5178a80001000000ff"),
    "A3": (0xA3, bytes([0x00]), "5178a30001000000ff"),
    "BB": (0xBB, bytes([0x01]), "5178bb0001000107ff"),
    "A4q3": (0xA4, bytes([0x33]), "5178a40001003399ff"),
    "AF": (0xAF, bytes([0xE0, 0x2E]), "5178af000200e02e89ff"),
    "PAPER": (0xA1, bytes([0x30, 0x00]), "5178a10002003000f9ff"),
    "BD25": (0xBD, bytes([0x19]), "5178bd000100194fff"),
    "BF": (0xBF, bytes([0x7F, 0x7F, 0x7F, 0x03]), "5178bf0004007f7f7f03a8ff"),
}
bad = 0
for name, (cmd, pay, expect) in VECTORS.items():
    got = frame(cmd, pay).hex()
    ok = got == expect
    bad += not ok
    print(name, "OK" if ok else f"FALLO got={got} exp={expect}")
print("TODO_OK" if bad == 0 else "HAY_FALLOS")
