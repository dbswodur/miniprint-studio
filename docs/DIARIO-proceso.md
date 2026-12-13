# Diario del proceso — MiniPrint Studio

> Bitácora honesta del proyecto: inquietudes, problemas, desarrollo y
> reverse engineering. Pensada para publicarse en GitHub junto al código.

## 0. La inquietud

Tenía una impresora térmica pequeña **MX10 (FunPrint)** que solo se podía
usar desde la app oficial del móvil. Sabía imprimir una nota desde la app
de un tirón, y eso me picaba: ¿por qué no desde el ordenador, con mi propio
texto, mis fotos y mis formatos?

Este repositorio es la respuesta: **del móvil a la terminal, y de la
terminal a una app de escritorio propia.**

## 1. Punto de partida: el zip

Todo empezó con un zip (`Funprint-ble.zip`) con 5 scripts de Python de un
proyecto previo:

| Archivo | Qué era |
|---|---|
| `mx10.py` | Librería BLE: conectar, pre-print, raster |
| `imprimir_nota.py` | Texto → imagen → impresora |
| `print_5178.py` | Prueba de protocolo + logs |
| `scan.py` | Escaneo de dispositivos BLE |
| `selftest_crc.py` | Verificación del framing |

El README ya contaba algo clave: el protocolo real era **51 78**, framing
`51 78 CMD 00 LEN_LO LEN_HI PAYLOAD CRC8-SMBus FF`, *reverse-engineered de
la app iPrint/FunPrint y verificado 8/8 contra capturas reales*. Los intentos
anteriores (protocolo `22 21`) no imprimían nada — están en `00-antiguo/`.

Esa carpeta quedó obsoleta pronto; el motor válido es el 51 78.

## 2. Primera sorpresa: en Mac no aparece la MAC

El proyecto estaba pensado para Windows. Al ejecutarlo en macOS falló
 enseguida:

```
RuntimeError: Impresora AA:BB:CC:DD:EE:FF no encontrada por BLE
```

**Causa:** en macOS CoreBluetooth no expone la dirección MAC; expone un
UUID aleatorio por dispositivo (`XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX`).
Buscar por MAC en Mac es buscar algo que nunca va a salir.

**Solución:** buscar por **nombre** (`--name MX10`) y tratar el UUID como
el ID válido en Mac. En Windows se sigue usando la MAC.

## 3. Segunda sorpresa: Python se cierra "inesperadamente"

Con el escaneo corregido, Python **se cerraba** sin mensaje al intentar
usar BLE. El informe de crash (`~/Library/Logs/DiagnosticReports/`)
decía:

> `TCC: attempted to access privacy-sensitive data without a usage
> description. The app's Info.plist must contain an
> NSBluetoothAlwaysUsageDescription key…`

El `Python.app` de python.org no trae esa clave, así que en vez de pedir
permiso, macOS lo aborta directamente (SIGABRT).

**Solución (aplicada en este Mac):**

```bash
PLIST="/Library/Frameworks/Python.framework/Versions/3.14/Resources/Python.app/Contents/Info.plist"
/usr/libexec/PlistBuddy -c "Add :NSBluetoothAlwaysUsageDescription string '...MX10 por BLE'" "$PLIST"
/usr/libexec/PlistBuddy -c "Add :NSBluetoothPeripheralUsageDescription string '...'" "$PLIST"
codesign -f -s - "/Library/Frameworks/Python.framework/Versions/3.14/Resources/Python.app"
```

Tras esto, el escaneo funcionó y la MX10 apareció como `XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX  MX10`.

> Lección: el permiso Bluetooth en Mac no vive en el script, vive en el
> bundle que lo lanza. Si quitas el permiso a Python, vuelve el crash.

## 4. Tercera sorpresa: el texto salía en espejo

La primera impresión salió ilegible: caracteres rotos, espejo horizontal.
El motor generaba bien la imagen (lo comprobé con un `preview.png`), así
que el fallo estaba en **cómo se empaquetaban los bits por fila**.

- Orden correcto para la MX10: **LSB primero** (`row |= 1 << (xx % 8)`),
  no MSB.
- Giro correcto: **0°** (sin rotar).

Dejado por defecto: `lsb=True, rotate=0`. Con flags `--lsb/--msb`,
`--rotate`, `--mirror` para experimentar sin tocar código.

## 5. Cuarta sorpresa: imprimía a trompicones

Desde el móvil salía de un tirón; desde Python, a pausas. La causa era el
`pace`: 50 ms por fila. La app oficial manda seguido y respeta el control
de flujo de la impresora (notificaciones `AE01…` de buffer lleno/libre).

**Solución:** `pace 0.05 → 0.01` (10 ms). Con 10 ms va fluido sin perder
filas. Flag `--pace` para ajustar (0 = a tope).

## 6. Fuentes en macOS

`imprimir_nota.py` buscaba fuentes solo en `C:\Windows\Fonts\`. Añadidas
las rutas de macOS (`Arial*.ttf` en Supplemental, `AppleGothic`,
`AppleSDGothicNeo`) y de Linux. Para térmica importa la **negrita**: se
priorizan las variantes Bold; el cuerpo por defecto va en negrita porque
la letra fina se pierde en el papel.

## 7. Formatos: negrita, cursiva, subrayado, titulares

Conorme el motor ya imprimible, añadí un mini-markup propio en
`text_to_rows()`:

- `**negrita**`, `*cursiva*`, `__subrayado__`
- `# / ## / ###` → titular en negrita grande (+12/+8/+6 pt)
- Limpieza de emojis (la térmica los saca como tofu)

Probado en papel con un resumen de prensa completo (titulares, negritas
y subrayados legibles). Flag `--no-markup` para desactivarlo.

## 8. Reverse engineering del APK: qué sirvió y qué no

Aquí va la parte honesta. Del APK oficial (iPrint/FunPrint) se extrajo el
**protocolo de impresión**: framing 51 78, comandos de pre-print
(A8/A3/BB/A4/A6/AF/BE), raster A2 de 48 bytes/fila, avance BD y papel A1,
calidad 0x33, lattice y energía. Eso está verificado contra capturas
reales y es lo que hace que este proyecto imprima.

**El resto no valió para nada práctico:**

- La UI oficial, sus categorías y su flujo de tienda son irrelevantes
  para imprimir desde PC.
- Los intentos con el protocolo antiguo (`22 21`, en `00-antiguo/`) eran
  código muerto: no imprimían.
- No se necesitó ni se usó ninguna credencial, cuenta o servicio:
  la MX10 habla BLE GATT (`AE01` escritura, `AE02/AE04/AE05/AE3C`
  notificaciones) y ahí acaba la historia.

En resumen: **del APK solo se aprovechó la conexión y el protocolo**;
todo lo demás (UI, formatos, app) es desarrollo propio posterior.

## 9. La app de escritorio clásica (Rust)

Paralelamente existía una app de escritorio en Rust/egui
(MiniPrint Simple, carpeta `Funprnt_similar/app/`): 4 pestañas
(Texto/Foto/Lista/Etiqueta), vista previa B/N de 384 px y envío a la
impresora mediante un puente Python (`imprimir_imagen.py`).

Dos problemas reales ahí:

1. **"Falta 'bleak'"**: la app lanzaba `python3` a secas, que en apps
   gráficas de macOS resuelve a `/usr/bin/python3` (3.9, sin bleak).
   En Terminal funcionaba por usar el 3.14. **Solución:** ruta completa
   al Python con dependencias, también en el botón "Instalar dependencias".
2. **Crash SIGABRT al imprimir desde Craft**: el informe culpaba a la app
   lanzadora (`ai.storyteller.craft-anything`, *responsibleProc*). Le
   faltaba la misma clave Bluetooth en **su** `Info.plist`. Añadida y
   re-firmada.

> Lección: cuando una GUI lanza Python, el permiso Bluetooth se hereda
> del bundle lanzador, no de Python. Hay que arreglarlo en los dos sitios.

## 10. MiniPrint Studio: la UI web propia

Con el motor probado, construí una UI web propia (Flask, puerto 8771) con
el lenguaje visual del **HWPX Manager**: fondo papel cálido, tarjetas,
botones pastilla naranjas, modo día/noche.

Estructura pensada como flujo, no como panel:

1. **Impresora** — Buscar → elegir → el ID queda guardado.
2. **Contenido** — Texto (con B/I/U y titular), Foto, Lista, Etiqueta.
3. **Vista previa e impresión** — B/N exacto, filas y mm estimados.

Extras que sí importan en el uso real:

- **Funciones de la app oficial:** orientación H/V, tamaño Default/A5,
  trazo Fino/Normal, densidad Clara/Media/Oscura/Ajustada (la densidad
  ajusta la **energía real** de impresión: `AF` = pct × 180; 65% ≈ 12000),
  patrón de foto Contenidos (B/N puro) / Gráficos (dithering
  Floyd-Steinberg), copias ×1–×9.
- **Conexión persistente:** conectar una vez y reutilizar el enlace BLE
  (adiós scan de 15 s en cada impresión); si la impresora se duerme,
  reconecta sola al imprimir.
- **Historial** de las últimas 20 impresiones y registro en vivo.

Verificado sin gastar papel (previews de los 4 modos, scan BLE, descarga
PNG) y con impresión real (resumen de prensa de 1142 líneas + test de
formatos de 1750 líneas, ambos OK).

## 11. Versión app empaquetada (patrón HWPX)

Para llevar el Studio a app instalable repetí el patrón del HWPX Manager:
`app.py` como entrada + PyInstaller, con ventana propia (pywebview) y
fallback a navegador.

- Mac: `MiniPrint Studio.app` (64 MB, firma ad-hoc, permisos Bluetooth
  en el bundle). Se compila con `./build-mac.sh`.
- Windows: carpeta `MiniPrintStudio.exe`, se compila en Windows con
  `build-win.bat`.
- `launcher.py` queda como lanzador de desarrollo (doble clic sin compilar).

Cambiar el diseño después no cuesta más: vive solo en
`templates/index.html`; recompilar son minutos.

## 12. Exploraciones de diseño (mockups, no adoptados)

Antes de cerrar la identidad probé direcciones alternativas, todas
descartadas o guardadas como referencia:

- **5 lenguajes:** noche térmica ámbar, claro minimal, consola industrial,
  «ticket» (la UI con forma de ticket) y «mando» compacto móvil.
- **5 estilos pixel:** Game Boy (4 tonos verdes), arcade neón, terminal
  CRT con scanlines, pastel Quest y mazmorra pergamino.
- **Paletas suaves del pixel P1 (Game Boy):** Arena, Sakura, Menta, Cielo
  y Grafito — porque el verde original era demasiado fuerte.
- **Paleta SNES (8BitDo):** gris claro `#E9E8F2`, lavanda `#ACA6DD`,
  índigo `#3D31A8`, bordes `#2F2E3D`. Muy bonita en mockup.
- **Propuesta actual — «Game Boy lila legible»:** el espíritu pixel
  (bordes gruesos, sombras duras, lila como acento) con la legibilidad y
  jerarquía **exactas** del diseño vigente. Tipografía del sistema, nada
  de fuente pixel en el contenido. Ver `docs/ui-gameboy-lila.html`.

La decisión final de tema queda abierta a propósito: el motor no depende
del tema.

## 13. Problemas abiertos / honestidad

- La MX10 **no se puede despertar por BLE**: si está dormida no anuncia.
  Hay que encenderla (LED verde parpadeando) y lanzar la impresión en
  esa ventana. Es hardware, no software.
- La primera conexión siempre tarda (scan de 15 s). La persistencia
  elimina ese coste en las siguientes.
- En macOS hay que repetir el arreglo de permisos si se reinstala Python
  o si se usa la app desde otro bundle lanzador (Craft, etc.).
- La app de Mac está firmada ad-hoc: en otro Mac Gatekeeper pedirá
  confirmación. La firma de desarrollador es trabajo futuro.
- FigCraft (storytold/figcraft) está instalado en este Mac y genera
  mockups `.figcraft` editables, pero su canal MCP requiere activar
  «Let AI agents use Craft apps» en ArtCraft Launcher; sin eso, los
  mockups se generaron como HTML y se fotografiaron con Playwright
  (útil incluso con la pantalla bloqueada).

## 14. Qué he conseguido, al final

- Imprimir texto, fotos, listas y etiquetas desde el ordenador, con
  formatos reales (negrita/cursiva/subrayado/titulares), densidad
  ajustable y copias.
- Una app propia (web y empaquetada) con conexión persistente e
  historial, reutilizando el protocolo reverse-engineered del APK —
  que es lo único que se necesitaba de él.
- Un Windows-ready zip con scripts + fuente de la app, para probar en
  otro equipo sin este Mac.

El móvil ya no es intermediario. La impresora, por fin, es una impresora
del ordenador.
