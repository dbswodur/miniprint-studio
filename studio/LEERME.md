# MiniPrint Studio

UI web para la impresora térmica **MX10 (FunPrint)** por BLE.
Estilo HWPX Manager: cabecera fija, tarjetas, modo día/noche.

```
Miniprint-studio/
├── app/        → app clásica de escritorio (Rust/egui, intacta)
├── scripts/    → puente Python (imprimir_nota, mx10, imprimir_imagen…)
└── studio/     → ESTA nueva UI web  ←
    ├── app.py
    ├── templates/index.html
    ├── requirements.txt
    └── history.json  (se crea solo)
```

## Uso

```bash
cd studio
python3 -m pip install -r requirements.txt
python3 app.py
# abre http://127.0.0.1:8771
```

## Flujo (3 pasos)

1. **Impresora** — Buscar → elige tu MX10 → el ID queda guardado.
   En Windows se usa la MAC (`AA:BB:CC:DD:EE:FF`); en Mac es un UUID largo.
2. **Contenido** — Texto (con `**negrita**`, `*cursiva*`, `__subrayado__`,
   `# titular`), Foto, Lista o Etiqueta.
3. **Vista previa e impresión** — ves el B/N exacto tal como sale,
   filas y mm estimados, e imprimes.

## Notas

- La MX10 solo anuncia BLE cuando está encendida (LED verde parpadeando).
- En Mac, la primera vez el sistema pide permiso de Bluetooth: acéptalo.
- `history.json` guarda las últimas 20 impresiones.

## Versión app (Mac / Windows)

Mismo patrón que HWPX Manager: `app.py` es la entrada; empaquetada abre
ventana propia (pywebview) y, si falla, el navegador.

```bash
# Mac (genera dist/MiniPrint Studio.app, 64 MB, sin necesitar Python)
./build-mac.sh

# Windows (en un Windows, genera dist\MiniPrintStudio\MiniPrintStudio.exe)
build-win.bat
```

- macOS: el bundle incluye permisos Bluetooth (`NSBluetoothAlwaysUsageDescription`) y firma ad-hoc.
- `launcher.py` es solo para desarrollo (doble clic sin compilar, elige puerto libre).
- Cambiar el diseño = editar `templates/index.html` y recompilar (minutos).

## Diario del repo

El proceso completo —inquietudes, problemas (MAC vs UUID, crash TCC,
espejo LSB, trompicones, permisos en bundles), desarrollo de la UI y
reverse engineering del APK (solo protocolo/conexion)— esta en
[`docs/DIARIO-proceso.md`](docs/DIARIO-proceso.md) y en [`DIARIO.md`](DIARIO.md).

Propuesta UI/UX «Game Boy lila legible»: [`docs/ui-gameboy-lila.html`](docs/ui-gameboy-lila.html).

## Que es esto

MiniPrint Studio imprime en la termica **MX10 (FunPrint)** por BLE desde
el ordenador: texto con formatos, fotos, listas y etiquetas, con vista
previa exacta, densidad real y conexion persistente.

## Uso rapido

```bash
cd studio
python3 -m pip install -r requirements.txt
python3 app.py            # http://127.0.0.1:8771
```

Sin UI (terminal, en `../scripts/`):

```bash
python imprimir_nota.py "texto" --name MX10        # Mac (UUID)
python imprimir_nota.py "texto" --mac AA:BB:CC:DD:EE:FF   # Windows (MAC)
```

## Diario del proceso

Inquietudes, problemas y reverse engineering (del APK solo se aprovecho
el protocolo de conexion): ver [`DIARIO.md`](DIARIO.md).

## Licencias / fuentes

- App y scripts de este repo: MIT (ver `LICENSE` si existe).
- Iconos: emojis del sistema y glifos Unicode, sin assets externos.
- Fuentes: Arial/AppleGothic del sistema (macOS) o Arial del sistema
  (Windows/Linux). Sin fuentes empaquetadas.
