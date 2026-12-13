# Build MiniPrint Studio (Windows .exe) — en un Windows

El PC destino **no necesita Python**: el ejecutable lleva todo empaquetado.

## Opción rápida (tu Windows)

1. Instala Python 3.11/3.12 desde https://www.python.org/downloads/
   (marca «Add python.exe to PATH»).
2. Dentro de `studio/` ejecuta:

```bat
build-win.bat
```

Eso instala PyInstaller + dependencias y genera:

```
dist\MiniPrintStudio\MiniPrintStudio.exe
```

3. Doble clic en el `.exe`. Se abre la ventana de MiniPrint Studio.
   La primera vez Windows pedirá permiso de Bluetooth: acéptalo.

## Opción automática (GitHub Actions)

Si subes el repo a GitHub, `.github/workflows/build-windows.yml`
compila el `.exe` en cada push a `main` y lo deja como artefacto
descargable en la pestaña Actions. Sin tocar nada más.

## Notas

- El comando de impresión usa `python3` del sistema solo en modo
  desarrollo; en la app empaquetada el motor BLE viene dentro del
  propio `.exe` (PyInstaller incluye bleak + Pillow vía `hiddenimports`).
- Si Windows SmartScreen avisa (app sin firmar), pulsa «Más información»
  → «Ejecutar de todas formas». La firma comercial es trabajo futuro.
