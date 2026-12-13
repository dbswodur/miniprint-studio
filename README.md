# MiniPrint Studio

Imprime en tu térmica **MX10 (FunPrint)** desde el ordenador: texto con
formatos, fotos, listas y etiquetas, con vista previa exacta, densidad
real y conexión persistente. Sin pasar por el móvil.

![MiniPrint Studio](docs/ui-gameboy-lila.png)

<p align="center"><img src="docs/assets/icon.png" width="120" alt="MiniPrint Studio icon"></p>

---

## Qué hace

- **Texto** con `**negrita**`, `*cursiva*`, `__subrayado__` y `# titulares`
- **Foto** en blanco y negro (umbral puro o trama con dithering)
- **Lista** con casillas marcables · **Etiqueta** grande con marco
- Densidad de impresión ajustable (energía real de la MX10), copias ×1–×9
- Conexión BLE persistente: conectas una vez, imprimes al instante
- Historial de las últimas impresiones

## Uso rápido

### App (recomendado)

| Plataforma | Cómo |
|---|---|
| macOS | `dist/MiniPrint Studio.app` — doble clic |
| Windows | Compila con `studio/build-win.bat` → `MiniPrintStudio.exe` (o descarga el artefacto de Actions) |

### Desde código

```bash
cd studio
python3 -m pip install -r requirements.txt
python3 app.py            # http://127.0.0.1:8771
```

### Sin UI (scripts)

```bash
cd scripts
python imprimir_nota.py "texto de prueba" --name MX10                 # Mac (UUID)
python imprimir_nota.py "texto de prueba" --mac AA:BB:CC:DD:EE:FF     # Windows (MAC)
python imprimir_nota.py -f nota.txt --name MX10 --font-size 28
```

## Requisitos

- Python 3.11+ · `flask pillow bleak` (`pip install -r studio/requirements.txt`)
- Impresora MX10 encendida (LED verde parpadeando) y sin la app móvil abierta
- En macOS, la primera vez el sistema pide permiso de Bluetooth: acéptalo

## Estructura

```
Miniprint-studio/
├── README.md          ← este archivo
├── studio/            ← app web (Flask) + launcher + specs PyInstaller
│   ├── app.py         ← servidor + motor
│   ├── templates/     ← interfaz (tema Game Boy lila legible)
│   ├── launcher.py    ← doble clic en desarrollo
│   ├── MiniPrint.spec / MiniPrint-win.spec
│   ├── build-mac.sh / build-win.bat
│   └── DIARIO.md      ← bitácora del proceso
├── scripts/           ← motor BLE reutilizable (mx10, imprimir_nota…)
├── docs/              ← diario, propuesta UI, capturas
└── .github/workflows/ ← build del .exe en cada push
```

## Historia

Cómo se pasó de un zip de scripts a una app publicable —problemas,
reverse engineering del protocolo 51 78 (lo único útil del APK),
soluciones y callejones sin salida— está contado en
[`studio/DIARIO.md`](studio/DIARIO.md).

## Licencia

MIT — úsalo, modifícalo y compártelo. La impresora y la app oficial
FunPrint/iPrint son marcas de sus respectivos propietarios; este
proyecto no está afiliado a ellos.

---

Hecho con una MX10, Python y mucha paciencia con Bluetooth.
