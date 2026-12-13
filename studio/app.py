#!/usr/bin/env python3
"""MiniPrint Studio — UI web para la impresora termica MX10 (FunPrint).

Estilo HWPX Manager: cabecera fija, tarjetas, modo dia/noche.
Flujo en 3 pasos: 1 Impresora · 2 Contenido · 3 Vista previa e impresion.

Uso:
    python3 app.py            -> abre http://127.0.0.1:8771
    python3 app.py --port 8771
"""

import argparse
import asyncio
import base64
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime

BASE = os.path.dirname(os.path.abspath(__file__))
# En la app empaquetada (PyInstaller) los recursos viven en _MEIPASS;
# en desarrollo, scripts/ esta junto a studio/.
RES_BASE = getattr(sys, "_MEIPASS", None) or os.path.dirname(BASE)
SCRIPTS = os.path.join(RES_BASE, "scripts")
if not os.path.isdir(SCRIPTS):
    SCRIPTS = os.path.join(os.path.dirname(BASE), "scripts")
sys.path.insert(0, SCRIPTS)

from flask import Flask, jsonify, render_template, request

try:
    from PIL import Image, ImageDraw, ImageFont
    HAVE_PIL = True
except Exception:
    HAVE_PIL = False

try:
    import imprimir_nota as nota
    HAVE_NOTA = True
except Exception as e:
    HAVE_NOTA = False
    NOTA_ERR = str(e)

try:
    from mx10 import MX10, PersistentMX10
    HAVE_MX10 = True
except Exception as e:
    HAVE_MX10 = False
    MX10_ERR = str(e)
    PersistentMX10 = None

# Conexion BLE persistente (evita el scan de 15 s en cada impresion)
CONN = PersistentMX10() if PersistentMX10 else None

app = Flask(__name__)

WIDTH = 384  # puntos de la MX10 (58 mm)


def _data_dir():
    """Carpeta escribible para history.json (en la app, fuera del bundle)."""
    if getattr(sys, "frozen", False):
        if sys.platform == "darwin":
            p = os.path.expanduser("~/Library/Application Support/MiniPrint Studio")
        elif sys.platform.startswith("win"):
            p = os.path.join(os.environ.get("APPDATA", BASE), "MiniPrint Studio")
        else:
            p = os.path.join(os.path.expanduser("~/.local/share"), "MiniPrint Studio")
        try:
            os.makedirs(p, exist_ok=True)
            return p
        except Exception:
            return BASE
    return BASE


HIST_PATH = os.path.join(_data_dir(), "history.json")

JOBS = {}
JOB_SEQ = [0]
JOB_LOCK = threading.Lock()
LAST_PREVIEW = {"png": None, "rows": 0, "mode": "", "title": ""}


# ---------------------------------------------------------------- utilidades

def _history():
    try:
        with open(HIST_PATH, encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return []


def _history_add(entry):
    try:
        h = _history()
        h.insert(0, entry)
        with open(HIST_PATH, "w", encoding="utf-8") as fh:
            json.dump(h[:20], fh, ensure_ascii=False, indent=1)
    except Exception:
        pass


def _png_bytes(img):
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _binarize_lsb(img):
    """PIL L -> filas de 48 bytes, 1=negro, LSB primero (lo que pide la MX10)."""
    if img.mode != "L":
        img = img.convert("L")
    w, h = img.size
    assert w == WIDTH, f"ancho {w}, se esperaban {WIDTH}"
    px = img.load()
    rows = []
    for yy in range(h):
        row = bytearray(48)
        for xx in range(WIDTH):
            if px[xx, yy] < 128:
                row[xx // 8] |= 1 << (xx % 8)
        rows.append(bytes(row))
    return rows


def _load_bold(size):
    for p in (
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/Supplemental/AppleGothic.ttf",
        "C:\\Windows\\Fonts\\arialbd.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ):
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            pass
    return ImageFont.load_default()


# ---------------------------------------------------------------- render

def render_texto(texto, font_size=28, orient="h", weight="normal", size_pct=100):
    """Markdown termico (**negrita** *cursiva* __subrayado__ # titular)."""
    if not HAVE_NOTA:
        raise RuntimeError(f"imprimir_nota no carga: {NOTA_ERR}")
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
        tmp = tf.name
    try:
        rows = nota.text_to_rows(
            texto, font_size, rotate=90 if orient == "v" else 0,
            mirror=False, lsb=True, preview=tmp, markup=True,
            base_bold=(weight == "normal"), content_pct=size_pct)
        with open(tmp, "rb") as fh:
            png = fh.read()
        return png, rows
    finally:
        try:
            os.unlink(tmp)
        except Exception:
            pass


def render_lista(titulo, items, font_size=28, orient="h", weight="normal",
               size_pct=100):
    lineas = []
    if (titulo or "").strip():
        lineas.append("# " + titulo.strip())
    for it in items or []:
        txt = (it.get("texto") or "").strip()
        if not txt:
            continue
        marca = "[X]" if it.get("hecho") else "[ ]"
        lineas.append(f"{marca} {txt}")
    if not lineas:
        lineas = ["# Lista vacia"]
    return render_texto("\n".join(lineas), font_size, orient, weight,
                         size_pct)


def render_etiqueta(texto, con_marco=True, size=72):
    if not HAVE_PIL:
        raise RuntimeError("Falta pillow")
    texto = (texto or "ETIQUETA").strip() or "ETIQUETA"
    font = _load_bold(size)
    img0 = Image.new("L", (WIDTH, 10))
    d0 = ImageDraw.Draw(img0)
    paras, maxw = [], WIDTH - 24
    for par in texto.split("\n"):
        words, cur = par.split(), ""
        for w_ in words:
            t = (cur + " " + w_).strip()
            if d0.textbbox((0, 0), t, font=font)[2] <= maxw or not cur:
                cur = t
            else:
                paras.append(cur)
                cur = w_
        paras.append(cur or " ")
    lh = size + 16
    img = Image.new("L", (WIDTH, 24 * 2 + lh * len(paras)), 255)
    d = ImageDraw.Draw(img)
    y = 24
    for ln in paras:
        wpx = d.textbbox((0, 0), ln, font=font)[2]
        d.text(((WIDTH - wpx) // 2, y), ln, fill=0, font=font)
        y += lh
    if con_marco:
        for k in range(3):
            d.rectangle([k, k, WIDTH - 1 - k, img.height - 1 - k], outline=0)
    return _png_bytes(img), _binarize_lsb(img)


def render_foto(pil_img, density_pct=55, pattern="dither"):
    if not HAVE_PIL:
        raise RuntimeError("Falta pillow")
    gris = pil_img.convert("L")
    w0, h0 = gris.size
    alto = max(32, min(1200, round(h0 * (WIDTH - 20) / max(1, w0))))
    chica = gris.resize((WIDTH - 20, alto), Image.LANCZOS)
    gain = max(0.3, min(2.0, density_pct / 55.0))
    chica = chica.point(lambda v: min(255, int(v * gain)))
    if pattern == "dither":
        bw = chica.convert("1", dither=Image.FLOYDSTEINBERG).convert("L")
    else:
        umbral = int(255 * (1 - max(5, min(100, density_pct)) / 100))
        bw = chica.point(lambda v: 0 if v < umbral else 255)
    pag = Image.new("L", (WIDTH, alto + 20), 255)
    pag.paste(bw, (10, 10))
    return _png_bytes(pag), _binarize_lsb(pag)


# ---------------------------------------------------------------- impresion

def _new_job(log_line):
    with JOB_LOCK:
        JOB_SEQ[0] += 1
        jid = JOB_SEQ[0]
    JOBS[jid] = {"id": jid, "estado": "buscar", "log": [log_line],
                 "filas": 0, "hechas": 0, "inicio": time.time()}
    return jid


def _job_log(jid, msg):
    J = JOBS.get(jid)
    if J is not None:
        J["log"].append(f"{datetime.now():%H:%M:%S} {msg}")


def _print_thread(jid, rows, mac, name, feed, pace, energy, copies,
                titulo, mode):
    J = JOBS[jid]
    J["filas"] = len(rows) * max(1, copies)
    try:
        if not HAVE_MX10:
            raise RuntimeError(f"mx10 no carga: {MX10_ERR}")
        # Via rapida: conexion persistente viva y mismo destino
        if (CONN is not None and CONN.is_alive()
                and mac == CONN.mac and name == CONN.name):
            J["estado"] = "imprimiendo"
            if energy != CONN.energy:
                _job_log(jid, f"Ajustando energia a {energy}...")
                CONN.set_energy(energy)
            _job_log(jid, "Conexion reutilizada, imprimiendo...")

            def _prog(n, total):
                J["hechas"] = n

            CONN.print_rows(rows, pace=pace, progress=_prog,
                            copies=copies)
            J["hechas"] = J["filas"]
            CONN.feed(feed)
            CONN.finish()
        else:
            # Sin conexion viva: conectar UNA vez y dejarla abierta.
            # La primera impresion tarda (scan 15 s); las siguientes van
            # directas por la via rapida de arriba.
            _job_log(jid, f"Conectando a {mac or name} (scan 15 s)...")
            J["estado"] = "buscar"
            CONN.connect(mac=mac, name=name, energy=energy)
            _job_log(jid, "Conectada (se mantiene abierta), imprimiendo...")
            J["estado"] = "imprimiendo"

            def _prog(n, total):
                J["hechas"] = n

            CONN.print_rows(rows, pace=pace, progress=_prog,
                            copies=copies)
            J["hechas"] = J["filas"]
            CONN.feed(feed)
            CONN.finish()
        J["estado"] = "ok"
        _job_log(jid, "Impresion OK. Revisa el papel.")
        _history_add({"cuando": datetime.now().isoformat(timespec="seconds"),
                      "modo": mode, "titulo": titulo[:60],
                      "filas": J["filas"]})
    except Exception as e:
        J["estado"] = "error"
        _job_log(jid, f"ERROR: {type(e).__name__}: {e}")


MX10_MAC_DEF = "AA:BB:CC:DD:EE:FF"


# ---------------------------------------------------------------- rutas

@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/ping")
def ping():
    return jsonify({"app": "miniprintstudio", "ok": True})


@app.get("/api/deps")
def deps():
    import importlib.util
    return jsonify({
        "pillow": importlib.util.find_spec("PIL") is not None,
        "bleak": importlib.util.find_spec("bleak") is not None,
        "mx10": HAVE_MX10,
        "nota": HAVE_NOTA,
        "python": sys.version.split()[0],
    })


@app.get("/api/scan")
def scan():
    try:
        from bleak import BleakScanner
    except Exception:
        return jsonify({"ok": False, "error": "Falta 'bleak'. Pulsa Instalar dependencias."}), 400

    async def go():
        try:
            devs = await BleakScanner.discover(timeout=8.0, return_adv=True)
            out = []
            for addr, (d, adv) in devs.items():
                try:
                    local = adv.local_name or ""
                except Exception:
                    local = ""
                try:
                    rssi = adv.rssi
                except Exception:
                    rssi = getattr(d, "rssi", "")
                out.append({"id": str(addr), "nombre": d.name or local or "(sin nombre)",
                            "rssi": rssi})
            return out
        except Exception:
            devs = await BleakScanner.discover(timeout=8.0)
            return [{"id": str(d.address), "nombre": d.name or "(sin nombre)",
                     "rssi": getattr(d, "rssi", "")} for d in devs]

    try:
        return jsonify({"ok": True, "aparatos": asyncio.run(go())})
    except Exception as e:
        return jsonify({"ok": False, "error": f"{type(e).__name__}: {e}"}), 500


def _connect_thread(jid, mac, name, energy):
    J = JOBS[jid]
    try:
        if CONN is None:
            raise RuntimeError(f"mx10 no carga: {MX10_ERR}")
        J["estado"] = "buscar"
        _job_log(jid, f"Conectando a {mac or name} (una sola vez)...")
        desc = CONN.connect(mac=mac, name=name, energy=energy)
        J["estado"] = "ok"
        _job_log(jid, f"Conectada ({desc}). Se mantiene abierta.")
    except Exception as e:
        J["estado"] = "error"
        _job_log(jid, f"ERROR: {type(e).__name__}: {e}")


@app.post("/api/connect")
def connect():
    data = request.get_json(force=True, silent=True) or {}
    mac = (data.get("mac") or "").strip()
    name = (data.get("name") or "").strip()
    energy = int(max(1000, min(20000, int(data.get("energy", 12000)))))
    if not mac and not name:
        return jsonify({"ok": False,
                        "error": "Falta el ID de la impresora (paso 1)."}), 400
    if CONN is None:
        return jsonify({"ok": False,
                        "error": f"mx10 no carga: {MX10_ERR}"}), 500
    if CONN.is_alive() and mac == CONN.mac and name == CONN.name:
        if energy != CONN.energy:
            try:
                CONN.set_energy(energy)
            except Exception as e:
                return jsonify({"ok": False, "error": str(e)}), 500
        return jsonify({"ok": True, "ya": True})
    jid = _new_job(f"Conexion persistente a {mac or name}...")
    JOBS[jid]["estado"] = "buscar"
    threading.Thread(target=_connect_thread, args=(jid, mac, name, energy),
                      daemon=True).start()
    return jsonify({"ok": True, "job": jid})


@app.post("/api/disconnect")
def disconnect():
    if CONN is None:
        return jsonify({"ok": False, "error": "sin soporte BLE"}), 500
    try:
        CONN.disconnect()
    except Exception:
        pass
    return jsonify({"ok": True})


@app.get("/api/status")
def status():
    if CONN is None:
        return jsonify({"ok": True, "conectada": False})
    alive = CONN.is_alive()
    return jsonify({
        "ok": True,
        "conectada": alive,
        "mac": CONN.mac,
        "name": CONN.name,
        "energy": CONN.energy,
        "desde": (datetime.fromtimestamp(CONN.connected_since)
                    .isoformat(timespec="seconds")
                    if alive and CONN.connected_since else None),
    })


@app.post("/api/preview")
def preview():
    data = request.get_json(force=True, silent=True) or {}
    mode = data.get("mode", "texto")
    orient = data.get("orient", "h")
    weight = data.get("weight", "normal")
    size_pct = int(data.get("size_pct", 100))
    density = int(data.get("density", 65))
    pattern = data.get("pattern", "dither")
    try:
        if mode == "texto":
            png, rows = render_texto(data.get("texto", ""),
                                     int(data.get("font_size", 28)),
                                     orient, weight, size_pct)
            titulo = (data.get("texto", "").strip().split("\n") or [""])[0][:60]
        elif mode == "lista":
            png, rows = render_lista(data.get("titulo", ""),
                                     data.get("items", []),
                                     int(data.get("font_size", 28)),
                                     orient, weight, size_pct)
            titulo = (data.get("titulo") or "Lista")[:60]
        elif mode == "etiqueta":
            png, rows = render_etiqueta(data.get("texto", ""),
                                        bool(data.get("marco", True)))
            titulo = (data.get("texto", "").strip().split("\n") or [""])[0][:60]
        elif mode == "foto":
            raw = data.get("imagen_b64", "")
            if "," in raw:
                raw = raw.split(",", 1)[1]
            pil = Image.open(io.BytesIO(base64.b64decode(raw)))
            png, rows = render_foto(pil, density, pattern)
            titulo = "Foto"
        else:
            return jsonify({"ok": False, "error": "modo desconocido"}), 400
    except Exception as e:
        return jsonify({"ok": False, "error": f"{type(e).__name__}: {e}"}), 500
    LAST_PREVIEW.update({"png": png, "rows": len(rows), "mode": mode,
                         "title": titulo})
    return jsonify({"ok": True, "png": "data:image/png;base64," +
                   base64.b64encode(png).decode(),
                   "filas": len(rows),
                   "mm": round(len(rows) / 8, 1)})


@app.post("/api/print")
def do_print():
    data = request.get_json(force=True, silent=True) or {}
    mode = data.get("mode", "texto")
    orient = data.get("orient", "h")
    weight = data.get("weight", "normal")
    size_pct = int(data.get("size_pct", 100))
    density = int(data.get("density", 65))
    pattern = data.get("pattern", "dither")
    copies = max(1, min(9, int(data.get("copies", 1))))
    energy = int(max(30, min(100, density)) * 180)
    try:
        if mode == "texto":
            png, rows = render_texto(data.get("texto", ""),
                                     int(data.get("font_size", 28)),
                                     orient, weight, size_pct)
            titulo = (data.get("texto", "").strip().split("\n") or [""])[0][:60]
        elif mode == "lista":
            png, rows = render_lista(data.get("titulo", ""),
                                     data.get("items", []),
                                     int(data.get("font_size", 28)),
                                     orient, weight, size_pct)
            titulo = (data.get("titulo") or "Lista")[:60]
        elif mode == "etiqueta":
            png, rows = render_etiqueta(data.get("texto", ""),
                                        bool(data.get("marco", True)))
            titulo = (data.get("texto", "").strip().split("\n") or [""])[0][:60]
        elif mode == "foto":
            raw = data.get("imagen_b64", "")
            if "," in raw:
                raw = raw.split(",", 1)[1]
            if not raw and LAST_PREVIEW["mode"] == "foto" and LAST_PREVIEW["png"]:
                # reutilizar ultima vista previa
                from PIL import Image as _I
                pil = _I.open(io.BytesIO(LAST_PREVIEW["png"]))
                w, h = pil.size
                assert w == WIDTH
                rows = _binarize_lsb(pil.convert("L"))
                png = LAST_PREVIEW["png"]
            else:
                pil = Image.open(io.BytesIO(base64.b64decode(raw)))
                png, rows = render_foto(pil, density, pattern)
            titulo = "Foto"
        else:
            return jsonify({"ok": False, "error": "modo desconocido"}), 400
    except Exception as e:
        return jsonify({"ok": False, "error": f"{type(e).__name__}: {e}"}), 500
    LAST_PREVIEW.update({"png": png, "rows": len(rows), "mode": mode,
                         "title": titulo})
    mac = (data.get("mac") or "").strip()
    name = (data.get("name") or "").strip()
    if not mac and not name:
        return jsonify({"ok": False,
                        "error": "Falta el ID de la impresora (paso 1)."}), 400
    jid = _new_job(f"Ticket '{titulo or mode}': {len(rows)} filas x{copies}.")
    th = threading.Thread(target=_print_thread,
                          args=(jid, rows, mac, name,
                                int(data.get("feed", 60)),
                                float(data.get("pace", 0.01)),
                                energy, copies,
                                titulo or mode, mode),
                          daemon=True)
    th.start()
    return jsonify({"ok": True, "job": jid})


@app.get("/api/job/<int:jid>")
def job(jid):
    J = JOBS.get(jid)
    if not J:
        return jsonify({"ok": False, "error": "trabajo desconocido"}), 404
    pct = round(100 * J["hechas"] / max(1, J["filas"]), 1)
    return jsonify({"ok": True, "estado": J["estado"], "log": J["log"][-40:],
                    "filas": J["filas"], "hechas": J["hechas"], "pct": pct})


@app.get("/api/download")
def download():
    from flask import send_file
    if not LAST_PREVIEW["png"]:
        return "Sin vista previa", 400
    return send_file(io.BytesIO(LAST_PREVIEW["png"]), mimetype="image/png",
                     as_attachment=True, download_name="miniprint.png")


@app.get("/api/history")
def history():
    return jsonify({"ok": True, "items": _history()})


@app.post("/api/install")
def install():
    def go():
        try:
            r = subprocess.run([sys.executable, "-m", "pip", "install",
                                "pillow", "bleak"],
                               capture_output=True, text=True, timeout=300)
            _job_log(jid, (r.stdout + r.stderr)[-2000:])
            JOBS[jid]["estado"] = "ok" if r.returncode == 0 else "error"
        except Exception as e:
            _job_log(jid, f"ERROR: {e}")
            JOBS[jid]["estado"] = "error"
    jid = _new_job("Instalando pillow + bleak...")
    JOBS[jid]["estado"] = "imprimiendo"
    threading.Thread(target=go, daemon=True).start()
    return jsonify({"ok": True, "job": jid})


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8771)
    ap.add_argument("--ui", choices=("auto", "webview", "browser", "none"),
                    default="auto" if getattr(sys, "frozen", False) else "none",
                    help="auto/webview abre ventana propia o navegador; "
                         "none solo sirve (modo terminal)")
    args = ap.parse_args()
    url = f"http://127.0.0.1:{args.port}/"
    print(f"MiniPrint Studio -> {url}")
    if args.ui == "none":
        app.run(host="127.0.0.1", port=args.port, debug=False, threaded=True)
    else:
        # Servidor en hilo + ventana webview (o navegador si no hay webview).
        import urllib.request as _url
        import webbrowser as _wb
        from werkzeug.serving import make_server

        srv = make_server("127.0.0.1", args.port, app, threaded=True)
        th = threading.Thread(target=srv.serve_forever, daemon=True)
        th.start()
        for _ in range(60):
            try:
                _url.urlopen(url + "api/ping", timeout=1)
                break
            except Exception:
                time.sleep(0.25)
        opened = False
        if args.ui in ("auto", "webview"):
            try:
                import webview
                webview.create_window("MiniPrint Studio", url,
                                      width=1220, height=860)
                webview.start(debug=False)
                opened = True
            except Exception:
                opened = False
        if not opened:
            _wb.open(url)
            try:
                th.join()
            except KeyboardInterrupt:
                pass
        try:
            srv.shutdown()
        except Exception:
            pass
