//! MiniPrint Simple: version sencilla de escritorio para impresoras termicas pequenas.
//! Pestañas: Texto, Foto, Lista, Etiqueta. Vista previa B/N real de 384 px
//! (papel termico de 58 mm) y envio a la impresora mediante la MAC y un
//! script de Python configurable.
//!
//! Uso: `miniprint_simple` abre la ventana normal.
//!      `miniprint_simple --screenshot salida.png` dibuja ~120 cuadros,
//!      guarda la foto de la ventana y sale (sin tomar el foco).

use std::path::PathBuf;
use std::process::Command;

use eframe::egui;

// ---------------------------------------------------------------------------
// Constantes
// ---------------------------------------------------------------------------

const ANCHO_58MM: u32 = 384;
const ANCHO_80MM: u32 = 576;
const MARGEN: u32 = 10;

// ---------------------------------------------------------------------------
// Fuente diminuta 5x7 para generar el PNG de impresion (legible en termica)
// ---------------------------------------------------------------------------

/// Devuelve las 7 filas de 5 bits de un caracter (mayusculas).
fn glifo(c: char) -> [u8; 7] {
    match c {
        // Letras
        'A' => [0x0E, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11],
        'B' => [0x1E, 0x11, 0x11, 0x1E, 0x11, 0x11, 0x1E],
        'C' => [0x0E, 0x11, 0x10, 0x10, 0x10, 0x11, 0x0E],
        'D' => [0x1E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x1E],
        'E' => [0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x1F],
        'F' => [0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x10],
        'G' => [0x0E, 0x11, 0x10, 0x17, 0x11, 0x11, 0x0F],
        'H' => [0x11, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11],
        'I' => [0x0E, 0x04, 0x04, 0x04, 0x04, 0x04, 0x0E],
        'J' => [0x07, 0x02, 0x02, 0x02, 0x02, 0x12, 0x0C],
        'K' => [0x11, 0x12, 0x14, 0x18, 0x14, 0x12, 0x11],
        'L' => [0x10, 0x10, 0x10, 0x10, 0x10, 0x10, 0x1F],
        'M' => [0x11, 0x1B, 0x15, 0x15, 0x11, 0x11, 0x11],
        'N' => [0x11, 0x19, 0x19, 0x15, 0x13, 0x13, 0x11],
        'O' => [0x0E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E],
        'P' => [0x1E, 0x11, 0x11, 0x1E, 0x10, 0x10, 0x10],
        'Q' => [0x0E, 0x11, 0x11, 0x11, 0x15, 0x12, 0x0D],
        'R' => [0x1E, 0x11, 0x11, 0x1E, 0x14, 0x12, 0x11],
        'S' => [0x0F, 0x10, 0x10, 0x0E, 0x01, 0x01, 0x1E],
        'T' => [0x1F, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04],
        'U' => [0x11, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E],
        'V' => [0x11, 0x11, 0x11, 0x11, 0x11, 0x0A, 0x04],
        'W' => [0x11, 0x11, 0x11, 0x15, 0x15, 0x1B, 0x11],
        'X' => [0x11, 0x11, 0x0A, 0x04, 0x0A, 0x11, 0x11],
        'Y' => [0x11, 0x11, 0x0A, 0x04, 0x04, 0x04, 0x04],
        'Z' => [0x1F, 0x01, 0x02, 0x04, 0x08, 0x10, 0x1F],
        // Numeros
        '0' => [0x0E, 0x11, 0x13, 0x15, 0x19, 0x11, 0x0E],
        '1' => [0x04, 0x0C, 0x04, 0x04, 0x04, 0x04, 0x0E],
        '2' => [0x0E, 0x11, 0x01, 0x02, 0x04, 0x08, 0x1F],
        '3' => [0x1F, 0x02, 0x04, 0x02, 0x01, 0x11, 0x0E],
        '4' => [0x02, 0x06, 0x0A, 0x12, 0x1F, 0x02, 0x02],
        '5' => [0x1F, 0x10, 0x1E, 0x01, 0x01, 0x11, 0x0E],
        '6' => [0x06, 0x08, 0x10, 0x1E, 0x11, 0x11, 0x0E],
        '7' => [0x1F, 0x01, 0x02, 0x04, 0x08, 0x08, 0x08],
        '8' => [0x0E, 0x11, 0x11, 0x0E, 0x11, 0x11, 0x0E],
        '9' => [0x0E, 0x11, 0x11, 0x0F, 0x01, 0x02, 0x0C],
        // Signos
        ' ' => [0; 7],
        '!' => [0x04, 0x04, 0x04, 0x04, 0x04, 0x00, 0x04],
        '"' => [0x0A, 0x0A, 0x0A, 0x00, 0x00, 0x00, 0x00],
        '#' => [0x0A, 0x1F, 0x0A, 0x0A, 0x1F, 0x0A, 0x00],
        '$' => [0x04, 0x0F, 0x14, 0x0E, 0x05, 0x1E, 0x04],
        '%' => [0x18, 0x19, 0x02, 0x04, 0x08, 0x13, 0x03],
        '&' => [0x0C, 0x12, 0x14, 0x08, 0x15, 0x12, 0x0D],
        '\'' => [0x04, 0x04, 0x08, 0x00, 0x00, 0x00, 0x00],
        '(' => [0x02, 0x04, 0x08, 0x08, 0x08, 0x04, 0x02],
        ')' => [0x08, 0x04, 0x02, 0x02, 0x02, 0x04, 0x08],
        '*' => [0x00, 0x04, 0x15, 0x0E, 0x15, 0x04, 0x00],
        '+' => [0x00, 0x04, 0x04, 0x1F, 0x04, 0x04, 0x00],
        ',' => [0x00, 0x00, 0x00, 0x00, 0x04, 0x04, 0x08],
        '-' => [0x00, 0x00, 0x00, 0x1F, 0x00, 0x00, 0x00],
        '.' => [0x00, 0x00, 0x00, 0x00, 0x00, 0x04, 0x04],
        '/' => [0x01, 0x02, 0x04, 0x08, 0x10, 0x10, 0x10],
        ':' => [0x00, 0x04, 0x04, 0x00, 0x04, 0x04, 0x00],
        ';' => [0x00, 0x04, 0x04, 0x00, 0x04, 0x04, 0x08],
        '<' => [0x02, 0x04, 0x08, 0x10, 0x08, 0x04, 0x02],
        '=' => [0x00, 0x00, 0x1F, 0x00, 0x1F, 0x00, 0x00],
        '>' => [0x08, 0x04, 0x02, 0x01, 0x02, 0x04, 0x08],
        '?' => [0x0E, 0x11, 0x01, 0x02, 0x04, 0x00, 0x04],
        '@' => [0x0E, 0x11, 0x01, 0x0D, 0x15, 0x15, 0x0E],
        '[' => [0x0E, 0x08, 0x08, 0x08, 0x08, 0x08, 0x0E],
        '\\' => [0x10, 0x10, 0x10, 0x08, 0x04, 0x02, 0x01],
        ']' => [0x0E, 0x02, 0x02, 0x02, 0x02, 0x02, 0x0E],
        '^' => [0x04, 0x0A, 0x11, 0x00, 0x00, 0x00, 0x00],
        '_' => [0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x1F],
        '{' => [0x02, 0x04, 0x04, 0x08, 0x04, 0x04, 0x02],
        '|' => [0x04, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04],
        '}' => [0x08, 0x04, 0x04, 0x02, 0x04, 0x04, 0x08],
        '~' => [0x00, 0x00, 0x08, 0x15, 0x02, 0x00, 0x00],
        // La Ñ se dibuja como N (la termica pequeña no da para la virgulilla)
        _ => [0x0E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E],
    }
}

/// Normaliza tildes y eñes a su letra base en mayusculas.
fn normaliza(c: char) -> char {
    match c {
        'á' | 'à' | 'ä' | 'â' | 'Á' | 'À' | 'Ä' | 'Â' => 'A',
        'é' | 'è' | 'ë' | 'ê' | 'É' | 'È' | 'Ë' | 'Ê' => 'E',
        'í' | 'ì' | 'ï' | 'î' | 'Í' | 'Ì' | 'Ï' | 'Î' => 'I',
        'ó' | 'ò' | 'ö' | 'ô' | 'Ó' | 'Ò' | 'Ö' | 'Ô' => 'O',
        'ú' | 'ù' | 'ü' | 'û' | 'Ú' | 'Ù' | 'Ü' | 'Û' => 'U',
        'ñ' | 'Ñ' => 'N',
        'ç' | 'Ç' => 'C',
        '¿' => '?',
        '¡' => '!',
        'º' | 'ª' => 'O',
        '€' => 'E',
        other => other.to_ascii_uppercase(),
    }
}

// ---------------------------------------------------------------------------
// Generador de imagen termica (1 bit, fondo blanco)
// ---------------------------------------------------------------------------

struct Pagina {
    img: image::GrayImage,
    y: u32,
    ancho: u32,
}

impl Pagina {
    fn nueva(ancho: u32, alto_estimado: u32) -> Self {
        let alto = alto_estimado.max(64);
        Self {
            img: image::GrayImage::from_pixel(ancho, alto, image::Luma([255u8])),
            y: MARGEN,
            ancho,
        }
    }

    fn crecer_si_hace_falta(&mut self, filas: u32) {
        let necesario = self.y + filas + MARGEN;
        if necesario > self.img.height() {
            let nuevo_alto = necesario + 400;
            let mut nueva =
                image::GrayImage::from_pixel(self.ancho, nuevo_alto, image::Luma([255u8]));
            image::imageops::replace(&mut nueva, &self.img, 0, 0);
            self.img = nueva;
        }
    }

    fn punto(&mut self, x: u32, y: u32) {
        if x < self.ancho && y < self.img.height() {
            self.img.put_pixel(x, y, image::Luma([0u8]));
        }
    }

    fn linea_horizontal(&mut self, x0: u32, x1: u32, y: u32, grueso: u32) {
        self.crecer_si_hace_falta(grueso + 2);
        for yy in y..y + grueso {
            for x in x0..x1.min(self.ancho) {
                self.punto(x, yy);
            }
        }
    }

    fn dibuja_caracter(&mut self, c: char, x: u32, y: u32, escala: u32) {
        let g = glifo(normaliza(c));
        #[allow(clippy::needless_range_loop)]
        for fila in 0..7 {
            for col in 0..5 {
                if g[fila] & (0x10 >> col) != 0 {
                    for dy in 0..escala {
                        for dx in 0..escala {
                            self.punto(x + (col as u32) * escala + dx, y + (fila as u32) * escala + dy);
                        }
                    }
                }
            }
        }
    }

    /// Dibuja texto con salto de linea automatico. Devuelve nada; avanza `y`.
    fn texto(&mut self, texto: &str, escala: u32, centrado: bool, espacio_linea: u32) {
        let paso_x = 6 * escala;
        let alto_linea = 7 * escala + espacio_linea;
        let max_por_linea = ((self.ancho - MARGEN * 2) / paso_x).max(4) as usize;
        // Cortar palabras largas y envolver.
        let mut lineas: Vec<String> = Vec::new();
        for parrafo in texto.split('\n') {
            if parrafo.trim().is_empty() {
                lineas.push(String::new());
                continue;
            }
            let mut actual = String::new();
            for palabra in parrafo.split_whitespace() {
                let candidata = if actual.is_empty() {
                    palabra.to_string()
                } else {
                    format!("{actual} {palabra}")
                };
                if candidata.chars().count() <= max_por_linea {
                    actual = candidata;
                } else {
                    if !actual.is_empty() {
                        lineas.push(actual);
                    }
                    // Palabra mas larga que la linea: partirla.
                    let mut resto = palabra;
                    while resto.chars().count() > max_por_linea {
                        let corte: String = resto.chars().take(max_por_linea).collect();
                        let nbytes = corte.len();
                        lineas.push(corte);
                        resto = resto[nbytes..].trim_start();
                        break;
                    }
                    actual = resto.to_string();
                }
            }
            lineas.push(actual);
        }
        for linea in lineas {
            self.crecer_si_hace_falta(alto_linea + 2);
            let n = linea.chars().count() as u32;
            let x_ini = if centrado {
                MARGEN + ((self.ancho - MARGEN * 2).saturating_sub(n * paso_x)) / 2
            } else {
                MARGEN
            };
            for (i, c) in linea.chars().enumerate() {
                self.dibuja_caracter(c, x_ini + i as u32 * paso_x, self.y, escala);
            }
            self.y += alto_linea;
        }
    }

    fn casilla(&mut self, marcada: bool, x: u32, y: u32, lado: u32) {
        self.crecer_si_hace_falta(lado + 4);
        for i in 0..lado {
            self.punto(x + i, y, );
            self.punto(x + i, y + lado - 1);
            self.punto(x, y + i);
            self.punto(x + lado - 1, y + i);
        }
        if marcada {
            // Palomita sencilla.
            let mut i = 0;
            while i < lado - 2 {
                self.punto(x + 2 + i, y + lado / 2 + i / 2);
                self.punto(x + lado - 3 - i / 2, y + 2 + i);
                i += 1;
            }
        }
    }

    fn recortar(self) -> image::GrayImage {
        let alto = (self.y + MARGEN).clamp(64, self.img.height());
        image::imageops::crop_imm(&self.img, 0, 0, self.ancho, alto).to_image()
    }
}

/// Convierte una GrayImage a ColorImage de egui para mostrarla tal cual.
fn a_color_image(g: &image::GrayImage) -> egui::ColorImage {
    let (w, h) = (g.width() as usize, g.height() as usize);
    let mut pix = Vec::with_capacity(w * h);
    for p in g.pixels() {
        let v = p[0];
        pix.push(egui::Color32::from_gray(v));
    }
    egui::ColorImage::new([w, h], pix)
}

/// Busca el puente incluido app/imprimir_imagen.py junto al ejecutable o en carpetas cercanas.
fn puente_incluido() -> Option<PathBuf> {
    let mut candidatos: Vec<PathBuf> = Vec::new();
    if let Ok(exe) = std::env::current_exe() {
        if let Some(dir) = exe.parent() {
            candidatos.push(dir.join("imprimir_imagen.py"));
            candidatos.push(dir.join("app").join("imprimir_imagen.py"));
            if let Some(padre) = dir.parent() {
                candidatos.push(padre.join("app").join("imprimir_imagen.py"));
            }
        }
    }
    if let Ok(cwd) = std::env::current_dir() {
        candidatos.push(cwd.join("imprimir_imagen.py"));
        candidatos.push(cwd.join("app").join("imprimir_imagen.py"));
    }
    for c in candidatos {
        if c.exists() {
            return Some(c);
        }
    }
    // Ruta típica del proyecto en tu Mac.
    let tipica = PathBuf::from("app/imprimir_imagen.py");
    if tipica.exists() {
        return Some(tipica);
    }
    None
}

fn imagen_texto(texto: &str, ancho: u32, escala_titulo: u32, escala_cuerpo: u32) -> image::GrayImage {
    let mut p = Pagina::nueva(ancho, 600);
    let mut lineas = texto.lines();
    if let Some(primera) = lineas.next() {
        if !primera.trim().is_empty() && escala_titulo > escala_cuerpo {
            p.texto(primera, escala_titulo, true, 6);
            p.y += 4;
            p.linea_horizontal(MARGEN, ancho - MARGEN, p.y, 2);
            p.y += 8;
        } else if !primera.trim().is_empty() {
            p.texto(primera, escala_cuerpo, false, 4);
        }
    }
    let resto: Vec<&str> = lineas.collect();
    if !resto.is_empty() {
        p.texto(&resto.join("\n"), escala_cuerpo, false, 4);
    }
    p.recortar()
}

fn imagen_lista(titulo: &str, items: &[(bool, String)], ancho: u32) -> image::GrayImage {
    let mut p = Pagina::nueva(ancho, 600);
    if !titulo.trim().is_empty() {
        p.texto(titulo, 3, true, 6);
        p.y += 4;
        p.linea_horizontal(MARGEN, ancho - MARGEN, p.y, 2);
        p.y += 10;
    }
    let escala: u32 = 2;
    let paso_x = 6 * escala;
    let max_por_linea = ((ancho - MARGEN * 2 - 30) / paso_x).max(4) as usize;
    for (hecha, texto) in items {
        p.crecer_si_hace_falta(30);
        p.casilla(*hecha, MARGEN, p.y, 16);
        // Envolver el texto del punto.
        let mut lineas: Vec<String> = Vec::new();
        let mut actual = String::new();
        for palabra in texto.split_whitespace() {
            let cand = if actual.is_empty() {
                palabra.to_string()
            } else {
                format!("{actual} {palabra}")
            };
            if cand.chars().count() <= max_por_linea {
                actual = cand;
            } else {
                lineas.push(actual);
                actual = palabra.to_string();
            }
        }
        lineas.push(actual);
        for (li, linea) in lineas.iter().enumerate() {
            let yy = p.y + li as u32 * (7 * escala + 4);
            p.crecer_si_hace_falta((li as u32 + 1) * (7 * escala + 4));
            for (i, c) in linea.chars().enumerate() {
                p.dibuja_caracter(c, MARGEN + 28 + i as u32 * paso_x, yy, escala);
            }
        }
        p.y += (lineas.len() as u32) * (7 * escala + 4) + 8;
    }
    p.recortar()
}

fn imagen_etiqueta(texto: &str, ancho: u32, con_marco: bool) -> image::GrayImage {
    let mut p = Pagina::nueva(ancho, 500);
    if con_marco {
        // Marco exterior (se dibuja al final con la altura real).
        let escala: u32 = 4;
        p.texto(texto, escala, true, 8);
        let mut final_img = p.recortar();
        let (w, h) = (final_img.width(), final_img.height());
        for x in 0..w {
            for k in 0..3 {
                final_img.put_pixel(x, k, image::Luma([0]));
                final_img.put_pixel(x, h - 1 - k, image::Luma([0]));
            }
        }
        for y in 0..h {
            for k in 0..3 {
                final_img.put_pixel(k, y, image::Luma([0]));
                final_img.put_pixel(w - 1 - k, y, image::Luma([0]));
            }
        }
        final_img
    } else {
        p.texto(texto, 4, true, 8);
        p.recortar()
    }
}

/// Foto a B/N termico: gris -> redimension -> umbral con la oscuridad elegida.
fn imagen_foto(origen: &image::DynamicImage, ancho: u32, oscuridad: u8) -> image::GrayImage {
    let gris = origen.to_luma8();
    let (w0, h0) = (gris.width(), gris.height());
    let alto = ((h0 as f32 * ancho as f32 / w0 as f32).round() as u32).clamp(32, 1200);
    let chica = image::imageops::resize(&gris, ancho - MARGEN * 2, alto, image::imageops::FilterType::Lanczos3);
    let umbral = 255u8.saturating_sub(oscuridad.saturating_mul(2).min(220));
    let (w, h) = (chica.width(), chica.height());
    let mut pag = image::GrayImage::from_pixel(ancho, h + MARGEN * 2, image::Luma([255u8]));
    for y in 0..h {
        for x in 0..w {
            let v = chica.get_pixel(x, y)[0];
            let fuera = if v < umbral { 0u8 } else { 255u8 };
            pag.put_pixel(x + MARGEN, y + MARGEN, image::Luma([fuera]));
        }
    }
    pag
}

// ---------------------------------------------------------------------------
// Estado de la app
// ---------------------------------------------------------------------------

#[derive(PartialEq, Clone, Copy)]
enum Pestana {
    Texto,
    Foto,
    Lista,
    Etiqueta,
}

struct PuntoLista {
    hecho: bool,
    texto: String,
}

struct App {
    pestana: Pestana,
    // Editores
    texto: String,
    foto_ruta: Option<PathBuf>,
    foto_original: Option<image::DynamicImage>,
    foto_textura: Option<egui::TextureHandle>,
    lista_titulo: String,
    lista: Vec<PuntoLista>,
    nuevo_punto: String,
    etiqueta: String,
    etiqueta_marco: bool,
    // Papel e impresion
    ancho_80: bool,
    oscuridad: u8,
    mac: String,
    modelo: String,
    script: String,
    comando: String,
    registro: Vec<String>,
    imprimiendo: bool,
    // Vista previa exacta (lo que sale al papel)
    previa: Option<image::GrayImage>,
    previa_textura: Option<egui::TextureHandle>,
    previa_sucia: bool,
    // Captura --screenshot
    modo_foto: Option<PathBuf>,
    cuadros: usize,
    foto_pedida: bool,
}

impl App {
    fn new(modo_foto: Option<PathBuf>) -> Self {
        let script_inicial = puente_incluido()
            .map(|p| p.to_string_lossy().to_string())
            .unwrap_or_default();
        Self {
            pestana: Pestana::Texto,
            texto: String::from("Mi primera nota\nEscribe aqui lo que quieras imprimir."),
            foto_ruta: None,
            foto_original: None,
            foto_textura: None,
            lista_titulo: String::from("Pendientes"),
            lista: vec![
                PuntoLista { hecho: true, texto: String::from("Comprar papel termico") },
                PuntoLista { hecho: false, texto: String::from("Probar la impresora") },
                PuntoLista { hecho: false, texto: String::from("Imprimir una foto") },
            ],
            nuevo_punto: String::new(),
            etiqueta: String::from("OFERTA"),
            etiqueta_marco: true,
            ancho_80: false,
            oscuridad: 60,
            mac: String::new(),
            modelo: String::from("MX10"),
            script: script_inicial,
            comando: String::from("/Library/Frameworks/Python.framework/Versions/3.14/bin/python3 {script} --mac {mac} --image {imagen}"),
            registro: vec![String::from("Lista para tu MX10. Tu ID ya esta escrito y el puente ya viene elegido. Solo pulsa Imprimir. Si dice que falta 'bleak', pulsa Instalar dependencias.")],
            imprimiendo: false,
            previa: None,
            previa_textura: None,
            previa_sucia: true,
            modo_foto,
            cuadros: 0,
            foto_pedida: false,
        }
    }

    fn ancho(&self) -> u32 {
        if self.ancho_80 { ANCHO_80MM } else { ANCHO_58MM }
    }

    fn log(&mut self, linea: impl Into<String>) {
        self.registro.push(linea.into());
        if self.registro.len() > 200 {
            let sobran = self.registro.len() - 200;
            self.registro.drain(..sobran);
        }
    }

    fn regenerar_previa(&mut self) {
        let ancho = self.ancho();
        let img = match self.pestana {
            Pestana::Texto => imagen_texto(&self.texto.clone(), ancho, 3, 2),
            Pestana::Foto => match &self.foto_original {
                Some(f) => imagen_foto(f, ancho, self.oscuridad),
                None => {
                    let mut p = Pagina::nueva(ancho, 200);
                    p.texto("Elige una foto con el boton de arriba.", 2, true, 4);
                    p.recortar()
                }
            },
            Pestana::Lista => {
                let items: Vec<(bool, String)> =
                    self.lista.iter().map(|p| (p.hecho, p.texto.clone())).collect();
                imagen_lista(&self.lista_titulo.clone(), &items, ancho)
            }
            Pestana::Etiqueta => imagen_etiqueta(&self.etiqueta.clone(), ancho, self.etiqueta_marco),
        };
        self.previa = Some(img);
        self.previa_textura = None; // se recrea al mostrar
        self.previa_sucia = false;
    }

    fn guardar_previa_png(&mut self, destino: &std::path::Path) -> Result<(), String> {
        if self.previa_sucia || self.previa.is_none() {
            self.regenerar_previa();
        }
        let previa = self.previa.as_ref().ok_or_else(|| String::from("No hay vista previa."))?;
        image::DynamicImage::ImageLuma8(previa.clone())
            .save(destino)
            .map_err(|e| format!("No se pudo guardar: {e}"))?;
        Ok(())
    }

    fn ejecutar_comando(&mut self, cmd: &str) {
        self.log(format!("Ejecutando: {cmd}"));
        let salida = if cfg!(target_os = "windows") {
            Command::new("cmd").args(["/C", cmd]).output()
        } else {
            Command::new("sh").args(["-c", cmd]).output()
        };
        match salida {
            Ok(s) => {
                let ok = s.status.success();
                let out = String::from_utf8_lossy(&s.stdout);
                let err = String::from_utf8_lossy(&s.stderr);
                let junto = format!("{} {}", out, err);
                if !out.trim().is_empty() {
                    // Mostrar solo las primeras líneas para no llenar el registro.
                    let recortada: String = out.trim().lines().take(12).collect::<Vec<_>>().join("\n");
                    self.log(format!("Respuesta: {recortada}"));
                }
                if !err.trim().is_empty() {
                    let recortada: String = err.trim().lines().take(12).collect::<Vec<_>>().join("\n");
                    self.log(format!("Aviso: {recortada}"));
                }
                if junto.contains("No module named 'bleak'")
                    || junto.contains("No module named \"bleak\"")
                    || junto.contains("Falta el modulo 'bleak'")
                    || junto.contains("Falta 'bleak'")
                {
                    self.log("Te falta 'bleak'. Pulsa 'Instalar dependencias' y vuelve a probar. O en Terminal: python3 -m pip install --user pillow bleak");
                }
                if junto.contains("No module named 'PIL'")
                    || junto.contains("No module named \"PIL\"")
                    || junto.contains("Falta 'pillow'")
                {
                    self.log("Te falta 'pillow'. Pulsa 'Instalar dependencias'.");
                }
                self.log(if ok {
                    String::from("Termino. Revisa el papel de la impresora.")
                } else {
                    format!("El comando termino con codigo {}.", s.status)
                });
            }
            Err(e) => self.log(format!("No se pudo ejecutar: {e}")),
        }
    }

    fn imprimir(&mut self) {
        if self.imprimiendo {
            return;
        }
        if self.mac.trim().is_empty() {
            self.log("Falta el ID de la MX10 (arriba a la izquierda).");
            return;
        }
        if self.script.trim().is_empty() {
            self.log("Falta elegir tu script de Python. Pulsa 'Usar puente incluido'.");
            return;
        }
        self.imprimiendo = true;
        // 1) PNG temporal con lo que se ve en la vista previa.
        let tmp = std::env::temp_dir().join(format!("miniprint_{}.png", std::process::id()));
        if let Err(e) = self.guardar_previa_png(&tmp) {
            self.log(e);
            self.imprimiendo = false;
            return;
        }
        // 2) Armar el comando con {script} {mac} {imagen}.
        let cmd = self
            .comando
            .replace("{script}", &self.script)
            .replace("{mac}", self.mac.trim())
            .replace("{imagen}", &tmp.to_string_lossy());
        self.ejecutar_comando(&cmd);
        self.imprimiendo = false;
    }

    fn probar_sin_imprimir(&mut self) {
        if self.script.trim().is_empty() {
            self.log("Falta el puente. Pulsa 'Usar puente incluido'.");
            return;
        }
        let tmp = std::env::temp_dir().join(format!("miniprint_prueba_{}.png", std::process::id()));
        if let Err(e) = self.guardar_previa_png(&tmp) {
            self.log(e);
            return;
        }
        // Llamar directo al puente con --dry-run (no necesita la impresora).
        let cmd = format!(
            "/Library/Frameworks/Python.framework/Versions/3.14/bin/python3 \"{}\" --mac \"{}\" --image \"{}\" --dry-run",
            self.script,
            self.mac.trim(),
            tmp.to_string_lossy()
        );
        self.ejecutar_comando(&cmd);
    }

    fn instalar_dependencias(&mut self) {
        self.log("Instalando pillow + bleak (puede tardar 1-2 min)...");
        let cmd = "/Library/Frameworks/Python.framework/Versions/3.14/bin/python3 -m pip install pillow bleak";
        self.ejecutar_comando(cmd);
    }

    fn usar_puente_incluido(&mut self) {
        if let Some(p) = puente_incluido() {
            self.script = p.to_string_lossy().to_string();
            self.log(format!("Puente: {}", self.script));
        } else {
            self.log("No encuentro imprimir_imagen.py. Usa Elegir y buscalo en app/.");
        }
    }
}

// ---------------------------------------------------------------------------
// Interfaz
// ---------------------------------------------------------------------------

impl eframe::App for App {
    fn update(&mut self, ctx: &egui::Context, _frame: &mut eframe::Frame) {
        // ---- Modo captura: ~120 cuadros, foto, salir, sin tomar el foco ----
        if self.modo_foto.is_some() {
            self.cuadros += 1;
            if self.cuadros == 110 && !self.foto_pedida {
                ctx.send_viewport_cmd(egui::ViewportCommand::Screenshot(
                    egui::UserData::default(),
                ));
                self.foto_pedida = true;
            }
            if self.foto_pedida {
                let mut tomada: Option<std::sync::Arc<egui::ColorImage>> = None;
                ctx.input(|entrada| {
                    for ev in &entrada.events {
                        if let egui::Event::Screenshot { image, .. } = ev {
                            tomada = Some(image.clone());
                        }
                    }
                });
                if let Some(img) = tomada {
                    let destino = self.modo_foto.clone().unwrap();
                    let w = img.size[0] as u32;
                    let h = img.size[1] as u32;
                    let mut buf: image::RgbaImage = image::ImageBuffer::new(w.max(1), h.max(1));
                    for (i, px) in img.pixels.iter().enumerate() {
                        let x = (i % img.size[0]) as u32;
                        let y = (i / img.size[0]) as u32;
                        buf.put_pixel(x, y, image::Rgba([px.r(), px.g(), px.b(), px.a()]));
                    }
                    let _ = image::DynamicImage::ImageRgba8(buf).save(&destino);
                    ctx.send_viewport_cmd(egui::ViewportCommand::Close);
                    return;
                } else if self.cuadros > 160 {
                    ctx.send_viewport_cmd(egui::ViewportCommand::Close);
                    return;
                }
            }
            ctx.request_repaint();
        }

        if self.previa_sucia {
            self.regenerar_previa();
        }

        egui::TopBottomPanel::top("barra").show(ctx, |ui| {
            ui.horizontal(|ui| {
                ui.heading("MiniPrint Simple");
                ui.label("texto · foto · lista · etiqueta para tu impresora térmica");
            });
        });

        egui::SidePanel::left("conexion").resizable(false).default_width(300.0).show(ctx, |ui| {
            ui.heading("Impresora MX10");
            ui.label("Modelo:");
            if ui.text_edit_singleline(&mut self.modelo).changed() {
            }
            ui.label("MAC o ID Bluetooth (en Mac a veces es un UUID largo):");
            if ui.text_edit_singleline(&mut self.mac).changed() {
                // solo texto, nada que regenerar
            }
            ui.small("Tu ID actual ya viene escrito. Solo cambialo si tu Mac le da otro nombre.");
            ui.label("Tu script de Python:");
            ui.horizontal(|ui| {
                ui.text_edit_singleline(&mut self.script);
                if ui.button("Elegir…").clicked() {
                    if let Some(f) = rfd::FileDialog::new().add_filter("Python", &["py"]).pick_file() {
                        self.script = f.to_string_lossy().to_string();
                        self.log(format!("Script: {}", self.script));
                    }
                }
            });
            if ui.button("Usar puente incluido").clicked() {
                self.usar_puente_incluido();
            }
            ui.small("El puente incluido es app/imprimir_imagen.py. Ya viene elegido.");
            ui.label("Comando para imprimir ({script} {mac} {imagen}):");
            ui.text_edit_singleline(&mut self.comando);
            ui.horizontal(|ui| {
                if ui.selectable_label(!self.ancho_80, "Papel 58 mm").clicked() {
                    self.ancho_80 = false;
                    self.previa_sucia = true;
                }
                if ui.selectable_label(self.ancho_80, "Papel 80 mm").clicked() {
                    self.ancho_80 = true;
                    self.previa_sucia = true;
                }
            });
            ui.horizontal(|ui| {
                ui.label("Oscuridad (fotos):");
                if ui.add(egui::Slider::new(&mut self.oscuridad, 10..=110)).changed() {
                    self.previa_sucia = true;
                }
            });
            ui.separator();
            ui.horizontal(|ui| {
                let puede = !self.imprimiendo;
                ui.add_enabled_ui(puede, |ui| {
                    if ui.button("🖨  Imprimir").clicked() {
                        self.imprimir();
                    }
                    if ui.button("💾 Guardar imagen").clicked() {
                        let nombre = match self.pestana {
                            Pestana::Texto => "nota.png",
                            Pestana::Foto => "foto.png",
                            Pestana::Lista => "lista.png",
                            Pestana::Etiqueta => "etiqueta.png",
                        };
                        if let Some(dest) = rfd::FileDialog::new().set_file_name(nombre).save_file() {
                            match self.guardar_previa_png(&dest) {
                                Ok(()) => self.log(format!("Guardada en {}", dest.display())),
                                Err(e) => self.log(e),
                            }
                        }
                    }
                });
            });
            ui.horizontal(|ui| {
                if ui.button("Probar sin imprimir").clicked() {
                    self.probar_sin_imprimir();
                }
                if ui.button("Instalar dependencias").clicked() {
                    self.instalar_dependencias();
                }
            });
            ui.small("Probar revisa la imagen sin gastar papel. Instalar agrega pillow + bleak.");
            if self.imprimiendo {
                ui.label("Imprimiendo…");
            }
            ui.separator();
            ui.heading("Registro");
            egui::ScrollArea::vertical().max_height(160.0).stick_to_bottom(true).show(ui, |ui| {
                for linea in &self.registro {
                    ui.label(linea);
                }
            });
            ui.separator();
            ui.collapsing("¿Necesito mi script?", |ui| {
                ui.label("Ya viene uno listo: app/imprimir_imagen.py. Eligelo con Elegir… y deja el comando como esta.");
                ui.label("Tu script imprimir_nota.py imprime texto; la app en cambio genera una imagen PNG y este puente la lleva a la MX10 con tu ID.");
                ui.label("Ese ID largo (XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX) es normal en Mac: es como la Mac llama a tu impresora por Bluetooth. Se pasa tal cual con --mac.");
                ui.label("Si el ID cambia, el puente busca por nombre (--name MX10). Prueba primero con Guardar imagen y luego Imprimir.");
            });
        });

        egui::CentralPanel::default().show(ctx, |ui| {
            ui.horizontal(|ui| {
                for (nombre, p) in [("Texto", Pestana::Texto), ("Foto", Pestana::Foto), ("Lista", Pestana::Lista), ("Etiqueta", Pestana::Etiqueta)] {
                    if ui.selectable_label(self.pestana == p, nombre).clicked() {
                        self.pestana = p;
                        self.previa_sucia = true;
                    }
                }
            });
            ui.separator();

            match self.pestana {
                Pestana::Texto => {
                    ui.label("Primera línea = título. El resto = cuerpo.");
                    if ui.text_edit_multiline(&mut self.texto).changed() {
                        self.previa_sucia = true;
                    }
                }
                Pestana::Foto => {
                    ui.horizontal(|ui| {
                        if ui.button("📷 Elegir foto…").clicked() {
                            if let Some(f) = rfd::FileDialog::new()
                                .add_filter("Imagen", &["png", "jpg", "jpeg", "bmp", "webp"])
                                .pick_file()
                            {
                                match image::open(&f) {
                                    Ok(d) => {
                                        self.foto_original = Some(d);
                                        self.foto_ruta = Some(f.clone());
                                        self.foto_textura = None;
                                        self.previa_sucia = true;
                                        self.log(format!("Foto: {}", f.display()));
                                    }
                                    Err(e) => self.log(format!("No se pudo abrir la foto: {e}")),
                                }
                            }
                        }
                        if let Some(r) = &self.foto_ruta {
                            ui.label(format!("{}", r.display()));
                        }
                    });
                    if self.foto_original.is_some() && self.foto_textura.is_none() {
                        if let Some(d) = &self.foto_original {
                            let rgb = d.to_rgba8();
                            let (w, h) = (rgb.width() as usize, rgb.height() as usize);
                            let mut pix = Vec::with_capacity(w * h);
                            for p in rgb.pixels() {
                                pix.push(egui::Color32::from_rgba_unmultiplied(p[0], p[1], p[2], p[3]));
                            }
                            let ci = egui::ColorImage::new([w, h], pix);
                            self.foto_textura = Some(ctx.load_texture("foto", ci, egui::TextureOptions::LINEAR));
                        }
                    }
                    if let Some(t) = &self.foto_textura {
                        ui.label("Original:");
                        let max_w = ui.available_width().min(420.0);
                        let size = t.size_vec2();
                        let escala = (max_w / size.x).min(1.0).min(260.0 / size.y);
                        ui.image((t.id(), size * escala));
                    } else {
                        ui.label("Aún no hay foto. Al elegirla verás aquí el original y a la derecha el B/N tal como sale.");
                    }
                }
                Pestana::Lista => {
                    ui.label("Título de la lista:");
                    if ui.text_edit_singleline(&mut self.lista_titulo).changed() {
                        self.previa_sucia = true;
                    }
                    ui.separator();
                    let mut quitar: Option<usize> = None;
                    let mut cambio = false;
                    for (i, punto) in self.lista.iter_mut().enumerate() {
                        ui.horizontal(|ui| {
                            if ui.checkbox(&mut punto.hecho, "").changed() {
                                cambio = true;
                            }
                            if ui.text_edit_singleline(&mut punto.texto).changed() {
                                cambio = true;
                            }
                            if ui.button("✕").clicked() {
                                quitar = Some(i);
                            }
                        });
                    }
                    if let Some(i) = quitar {
                        self.lista.remove(i);
                        cambio = true;
                    }
                    if cambio {
                        self.previa_sucia = true;
                    }
                    ui.horizontal(|ui| {
                        ui.text_edit_singleline(&mut self.nuevo_punto);
                        if ui.button("＋ Añadir").clicked() && !self.nuevo_punto.trim().is_empty() {
                            self.lista.push(PuntoLista { hecho: false, texto: self.nuevo_punto.trim().to_string() });
                            self.nuevo_punto.clear();
                            self.previa_sucia = true;
                        }
                    });
                }
                Pestana::Etiqueta => {
                    ui.label("Texto grande para carteles y etiquetas:");
                    if ui.text_edit_multiline(&mut self.etiqueta).changed() {
                        self.previa_sucia = true;
                    }
                    if ui.checkbox(&mut self.etiqueta_marco, "Con marco grueso").changed() {
                        self.previa_sucia = true;
                    }
                }
            }

            ui.separator();
            ui.heading("Vista previa (B/N tal como sale)");
            if self.previa_textura.is_none() {
                if let Some(g) = &self.previa {
                    let ci = a_color_image(g);
                    self.previa_textura = Some(ctx.load_texture("previa", ci, egui::TextureOptions::NEAREST));
                }
            }
            if let Some(t) = &self.previa_textura {
                egui::ScrollArea::both().max_height(320.0).show(ui, |ui| {
                    ui.image((t.id(), t.size_vec2()));
                });
            }
            if ui.button("Actualizar vista previa").clicked() {
                self.regenerar_previa();
            }
        });
    }
}

// ---------------------------------------------------------------------------
// Arranque
// ---------------------------------------------------------------------------

fn main() -> eframe::Result<()> {
    // Opcion --screenshot <archivo.png>
    let args: Vec<String> = std::env::args().collect();
    let mut modo_foto: Option<PathBuf> = None;
    let mut i = 1;
    while i < args.len() {
        if args[i] == "--screenshot" && i + 1 < args.len() {
            modo_foto = Some(PathBuf::from(&args[i + 1]));
            i += 2;
        } else {
            i += 1;
        }
    }
    let es_foto = modo_foto.is_some();

    let mut vista = egui::ViewportBuilder::default()
        .with_title("MiniPrint Simple")
        .with_inner_size([1020.0, 740.0]);
    if es_foto {
        // Sin tomar el foco, para no molestar mientras se comprueba.
        vista = vista.with_active(false);
        #[cfg(target_os = "windows")]
        {
            vista = vista.with_window_level(egui::WindowLevel::AlwaysOnBottom);
        }
    }

    let mut opciones = eframe::NativeOptions {
        viewport: vista,
        ..Default::default()
    };
    #[cfg(target_os = "macos")]
    {
        if es_foto {
            // No activarse aunque haya otras apps delante (en macOS la
            // ventana tapada puede dejar de dibujar: aqui NO la bajamos).
            opciones.event_loop_builder = Some(Box::new(|constructor| {
                use winit::platform::macos::EventLoopBuilderExtMacOS;
                constructor.with_activate_ignoring_other_apps(false);
            }));
        }
    }

    eframe::run_native(
        "MiniPrint Simple",
        opciones,
        Box::new(move |_cc| Ok(Box::new(App::new(modo_foto)))),
    )
}

#[cfg(test)]
mod pruebas {
    use super::*;

    #[test]
    fn genera_las_cuatro_pestanas() {
        let t = imagen_texto("Titulo\nCuerpo con eñes y tildes: áéíóú ñ ¿?", 384, 3, 2);
        assert_eq!(t.width(), 384);
        assert!(t.height() > 50);
        let items = vec![
            (true, String::from("Uno")),
            (false, String::from("Dos con texto largo que debe envolverse solo en varias lineas")),
        ];
        let l = imagen_lista("Lista", &items, 384);
        assert_eq!(l.width(), 384);
        let e = imagen_etiqueta("OFERTA\n50%", 384, true);
        assert_eq!(e.width(), 384);
        let gris = image::GrayImage::from_pixel(100, 100, image::Luma([128u8]));
        let f = imagen_foto(&image::DynamicImage::ImageLuma8(gris), 384, 60);
        assert_eq!(f.width(), 384);
        // Palabra larguisima sin espacios no debe romper el envoltorio.
        let t2 = imagen_texto("Supercalifragilisticoespialidoso todo junto", 384, 3, 2);
        assert_eq!(t2.width(), 384);
        // Papel ancho.
        let w = imagen_texto("Hola", 576, 3, 2);
        assert_eq!(w.width(), 576);
    }
}
