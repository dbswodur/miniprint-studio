"""Imprime una nota de texto en la MX10. Uso:
  python imprimir_nota.py "texto..." [--font-size 28] [--feed 40]
  python imprimir_nota.py -f nota.txt
"""
import argparse
import asyncio
import sys
from PIL import Image, ImageDraw, ImageFont

from mx10 import MX10

WIDTH = 384  # dots

import re

_EMOJI_RE = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F]", flags=re.UNICODE)

_STYLE_FILES = {
    "regular": (
        "C:\\Windows\\Fonts\\arial.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/System/Library/Fonts/Supplemental/AppleGothic.ttf",
        "/System/Library/Fonts/AppleSDGothicNeo.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ),
    "bold": (
        "C:\\Windows\\Fonts\\arialbd.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/Supplemental/AppleGothic.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ),
    "italic": (
        "C:\\Windows\\Fonts\\ariali.ttf",
        "/System/Library/Fonts/Supplemental/Arial Italic.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf",
    ),
    "bolditalic": (
        "C:\\Windows\\Fonts\\arialbi.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold Italic.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-BoldOblique.ttf",
    ),
}

_font_cache = {}

def load_font(size: int, style: str = "bold"):
    key = (size, style)
    if key in _font_cache:
        return _font_cache[key]
    order = [style, "bold", "regular"] if style != "regular" else ["regular", "bold"]
    seen = []
    for s in order:
        for p in _STYLE_FILES.get(s, ()):
            if p not in seen:
                seen.append(p)
    for path in seen:
        try:
            f = ImageFont.truetype(path, size)
            _font_cache[key] = f
            return f
        except Exception:
            pass
    f = ImageFont.load_default()
    _font_cache[key] = f
    return f

def clean_text(s: str) -> str:
    s = _EMOJI_RE.sub("", s)
    s = s.replace("\u200d", "").replace("\u2640", "").replace("\u2642", "")
    return s

def parse_inline(s: str):
    """Devuelve [(texto, bold, italic, underline)]. Soporta **negrita**, *cursiva*, __subrayado__."""
    segs, buf = [], []
    bold = italic = ul = False
    i, n = 0, len(s)
    def flush():
        if buf:
            segs.append(("".join(buf), bold, italic, ul))
            buf.clear()
    while i < n:
        if s.startswith("**", i):
            flush(); bold = not bold; i += 2
        elif s.startswith("__", i):
            flush(); ul = not ul; i += 2
        elif s[i] == "*":
            flush(); italic = not italic; i += 1
        else:
            buf.append(s[i]); i += 1
    flush()
    return segs or [("", False, False, False)]

def style_font(size, bold, italic):
    if bold and italic:
        return load_font(size, "bolditalic")
    if bold:
        return load_font(size, "bold")
    if italic:
        return load_font(size, "italic")
    return load_font(size, "regular")

def wrap(draw, text, font, max_w):
    words, lines, cur = text.split(), [], ""
    for w_ in words:
        t = (cur + " " + w_).strip()
        if draw.textbbox((0, 0), t, font=font)[2] <= max_w or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w_
    if cur:
        lines.append(cur)
    return lines

def layout_paragraph(draw, para: str, size: int, max_w: int, base_bold: bool = True):
    """Trocea un párrafo con markup en líneas de palabras con estilo. Devuelve [(palabra, font, underline, es_header)]."""
    header_extra = 0
    p = para
    if p.startswith("### "):
        p, header_extra = p[4:], 6
    elif p.startswith("## "):
        p, header_extra = p[3:], 8
    elif p.startswith("# "):
        p, header_extra = p[2:], 12
    words = []  # (texto, bold, italic, ul, header)
    for txt, b, it, ul in parse_inline(p):
        bb = b or base_bold or (header_extra > 0)
        for w_ in txt.split(" "):
            if w_:
                words.append((w_, bb, it, ul, header_extra))
            words.append((" ", bb, it, ul, header_extra))
    lines, cur, cur_w = [], [], 0
    space_w_cache = {}
    for w_, b, it, ul, he in words:
        if w_ == " ":
            f = style_font(size + he, b, it)
            key = (f, he)
            if key not in space_w_cache:
                space_w_cache[key] = draw.textbbox((0, 0), " ", font=f)[2]
            sw = space_w_cache[key]
            cur.append((w_, f, ul, he))
            cur_w += sw
            continue
        f = style_font(size + he, b, it)
        ww = draw.textbbox((0, 0), w_, font=f)[2]
        if cur and cur_w + ww > max_w:
            lines.append(cur)
            cur, cur_w = [], 0
        cur.append((w_, f, ul, he))
        cur_w += ww
    if cur:
        lines.append(cur)
    if not lines:
        lines.append([])
    return lines

def text_to_rows(text: str, font_size=28, pad=20, rotate=0, mirror=False, lsb=True, preview="", markup=True, base_bold=True, content_pct=100) -> list:
    text = clean_text(text)
    W = max(200, int(WIDTH * max(40, min(100, content_pct)) / 100))
    off = (WIDTH - W) // 2
    img0 = Image.new("L", (W, 10))
    d0 = ImageDraw.Draw(img0)
    paras = text.split("\n")
    doc_lines = []  # lista de líneas, cada una lista de (palabra, font, ul, header_extra)
    for para in paras:
        if not para.strip():
            doc_lines.append(None)  # hueco
            continue
        if markup:
            doc_lines.extend(layout_paragraph(d0, para, font_size, W - 20, base_bold))
        else:
            font = load_font(font_size, "bold" if base_bold else "regular")
            for ln in wrap(d0, para, font, W - 20) or [""]:
                doc_lines.append([(ln, font, False, 0)] if ln else [])
    # medir alto total
    total_h = pad * 2
    line_h = []
    for ln in doc_lines:
        if ln is None:
            total_h += font_size // 2
            line_h.append(font_size // 2)
            continue
        mx = 0
        for _, f, _, he in ln:
            try:
                mx = max(mx, f.size + he)
            except Exception:
                mx = max(mx, font_size + he)
        h = (mx or font_size) + 10
        line_h.append(h)
        total_h += h
    img = Image.new("L", (W, total_h), 255)
    d = ImageDraw.Draw(img)
    y = pad
    for ln, h in zip(doc_lines, line_h):
        if ln is None:
            y += h
            continue
        x = 10
        for w_, f, ul, _he in ln:
            if w_ == " ":
                x += d.textbbox((0, 0), " ", font=f)[2]
                continue
            d.text((x, y), w_, fill=0, font=f)
            wpx = d.textbbox((0, 0), w_, font=f)[2]
            if ul:
                try:
                    asc, desc = f.getmetrics()
                    yy = y + asc + 2
                except Exception:
                    yy = y + h - 6
                d.line([(x, yy), (x + wpx, yy)], fill=0, width=2)
            x += wpx
        y += h
    if mirror:
        img = img.transpose(Image.FLIP_LEFT_RIGHT)
    if rotate:
        img = img.rotate(rotate, expand=True)
    # encajar en 384: centrar en horizontal; si es vertical y excede, reducir
    if img.width != WIDTH or img.height > 0:
        if img.width > WIDTH:
            s = WIDTH / img.width
            img = img.resize((WIDTH, max(1, int(img.height * s))), Image.LANCZOS)
        if img.width < WIDTH:
            base = Image.new("L", (WIDTH, img.height), 255)
            base.paste(img, ((WIDTH - img.width) // 2, 0))
            img = base
    if preview:
        try:
            img.save(preview)
            print(f"Preview guardado: {preview}")
        except Exception as e:
            print(f"No se pudo guardar preview: {e}")
    # binarizar: oscuro -> bit 1
    # MSB (normal) o LSB (algunas MX10 van al revés y sale espejo)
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

async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("texto", nargs="?", default="")
    ap.add_argument("-f", "--file", default="")
    ap.add_argument("--font-size", type=int, default=32)
    ap.add_argument("--feed", type=int, default=60)
    ap.add_argument("--rotate", type=int, default=0, help="0,90,180,270")
    ap.add_argument("--mirror", action="store_true", help="Espejo horizontal")
    ap.add_argument("--lsb", dest="lsb", action="store_true", default=True, help="Bits al revés (MX10 lo necesita)")
    ap.add_argument("--msb", dest="lsb", action="store_false", help="Fuerza orden MSB antiguo")
    ap.add_argument("--preview", default="preview.png", help="Guarda PNG de lo que se envia")
    ap.add_argument("--pace", type=float, default=0.01, help="Pausa entre filas (0 para ir a tope)")
    ap.add_argument("--no-markup", dest="markup", action="store_false", default=True, help="Desactiva **negrita** *cursiva* __subrayado__ y # titulos")
    ap.add_argument("--mac", default="AA:BB:CC:DD:EE:FF", help="MAC en Windows/Linux")
    ap.add_argument("--name", default="", help="Filtro por nombre BLE (en Mac usa esto, ej. MX10)")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()
    text = args.texto
    if args.file:
        with open(args.file, encoding="utf-8") as fh:
            text = fh.read()
    if not text.strip():
        print("Texto vacio, nada que imprimir.")
        return
    rows = text_to_rows(text, args.font_size, rotate=args.rotate, mirror=args.mirror, lsb=args.lsb, preview=args.preview, markup=args.markup)
    print(f"Lineas raster: {len(rows)}")
    p = MX10(mac=args.mac, name=args.name, verbose=args.verbose)
    try:
        await p.connect()
        print("Conectada, imprimiendo...")
        await p.print_rows(rows, pace=args.pace)
        await p.feed(args.feed)
        await p.finish()
        print("Impresion OK")
    finally:
        await p.disconnect()

if __name__ == "__main__":
    asyncio.run(main())
