"""Pasa un programa a renglones de texto con su posición: página web, PDF con texto o escaneo (OCR)."""
import os
import re
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor

import pymupdf
from PIL import Image, ImageFilter, ImageOps

pymupdf.TOOLS.mupdf_display_errors(False)
IDIOMA = os.environ.get("IDIOMA", "spa+eng")
HILOS = int(os.environ.get("HILOS", os.cpu_count() or 2))


def pagina_web(datos):
    h = datos.decode("latin-1")
    i = re.search(r"<div class=['\"]grouplightbox['\"]", h, re.I)
    if not i:
        return None
    h = re.sub(r"<div id=[\"']copyright1.*$", "", h[i.start():], flags=re.S | re.I)
    return re.sub(r"<script.*?</script>", "", h, flags=re.S | re.I)


def renglones_pdf(doc):
    """[[x0, y0, x1, y1, cuerpo, negrita, texto], ...] por página, en orden de lectura."""
    paginas = []
    for p in doc:
        filas = []
        for b in p.get_text("dict", flags=pymupdf.TEXT_PRESERVE_WHITESPACE)["blocks"]:
            for r in b.get("lines", []):
                t = "".join(s["text"] for s in r["spans"])
                if not t.strip():
                    continue
                s0 = max(r["spans"], key=lambda s: len(s["text"]))
                x0, y0, x1, y1 = r["bbox"]
                filas.append([round(x0, 1), round(y0, 1), round(x1, 1), round(y1, 1), round(s0["size"], 1), int(bool(s0["flags"] & 16) or "bold" in s0["font"].lower()), t])
        filas.sort(key=lambda f: (round(f[1] / 2), f[0]))
        paginas.append({"ancho": round(p.rect.width), "alto": round(p.rect.height), "renglones": filas})
    return paginas


def _ocr(png, psm="3", idioma=None):
    r = subprocess.run(["tesseract", png, "-", "-l", idioma or IDIOMA, "--psm", psm, "tsv"], capture_output=True, text=True, timeout=240,
                       env=dict(os.environ, OMP_THREAD_LIMIT="1"))
    filas, conf, act = [], [], None
    for l in r.stdout.splitlines()[1:]:
        c = l.split("\t")
        if len(c) < 12:
            continue
        clave = tuple(c[2:5])
        if c[0] == "5" and c[11].strip():
            x, y, w, h = map(int, c[6:10])
            if act and act[0] == clave:
                f = act[1]
                f[0], f[1], f[2], f[3] = min(f[0], x), min(f[1], y), max(f[2], x + w), max(f[3], y + h)
                f[4].append(c[11])
                f[6].append(float(c[10]))
            else:
                act = (clave, [x, y, x + w, y + h, [c[11]], clave[0] + "." + clave[1], [float(c[10])]])
                filas.append(act[1])
            conf.append(float(c[10]))
    return [[f[0], f[1], f[2], f[3], f[5], " ".join(f[4]), round(sum(f[6]) / len(f[6]))] for f in filas], (sum(conf) / len(conf) if conf else 0.0), len(conf)


def _pagina_escaneada(doc_bytes, n, carpeta):
    with pymupdf.open(stream=doc_bytes, filetype="pdf") as d:
        p = d[n]
        lado = max(p.rect.width, p.rect.height)
        ppp = min(300, int(300 * 1000 / lado)) if lado > 1000 else 300      # hojas gigantes: no más de unos 4.200 puntos de alto
        pix = p.get_pixmap(dpi=max(ppp, 120), colorspace=pymupdf.csGRAY)
        png = os.path.join(carpeta, "p%d.png" % n)
        pix.save(png)
    filas, conf, palabras = _ocr(png)
    mejor = (conf * min(palabras, 150), filas, conf, palabras, 0, False)
    if palabras < 15 or conf < 70:                     # fotocopia muy manchada: otra lectura con la hoja limpiada
        otro = png.replace(".png", "_l.png")
        with Image.open(png) as im:
            ImageOps.autocontrast(im.filter(ImageFilter.MedianFilter(5)), cutoff=2).save(otro)
        f2, c2, w2 = _ocr(otro, "6")
        if c2 * min(w2, 150) > mejor[0] * 1.1:
            mejor = (c2 * min(w2, 150), f2, c2, w2, 0, True)
        os.remove(otro)
    if mejor[3] < 15 or mejor[2] < 62:                 # puede estar de costado: probar los otros giros
        for g in (90, 270, 180):
            otro = png.replace(".png", "_%d.png" % g)
            with pymupdf.open(stream=doc_bytes, filetype="pdf") as d:
                m = pymupdf.Matrix(max(ppp, 120) / 72, max(ppp, 120) / 72).prerotate(g)
                d[n].get_pixmap(matrix=m, colorspace=pymupdf.csGRAY).save(otro)
            f2, c2, w2 = _ocr(otro)
            if c2 * min(w2, 150) > mejor[0] * 1.15:
                mejor = (c2 * min(w2, 150), f2, c2, w2, g, False)
            os.remove(otro)
    _, filas, conf, palabras, giro, limpia = mejor
    os.remove(png)
    return {"ancho": pix.width, "alto": pix.height, "giro": giro, "limpia": limpia, "confianza": round(conf, 1), "palabras": palabras, "renglones": filas}


def escaneo(datos):
    with pymupdf.open(stream=datos, filetype="pdf") as d:
        n = len(d)
    with tempfile.TemporaryDirectory() as c, ThreadPoolExecutor(HILOS) as ex:
        return list(ex.map(lambda i: _pagina_escaneada(datos, i, c), range(n)))


def leer(datos, viejo):
    """Devuelve (formato, contenido, páginas). `viejo`: viene del archivo de programas escaneados."""
    if datos[:4] != b"%PDF":
        h = pagina_web(datos)
        return ("web", h, None) if h else ("no figura", None, None)
    with pymupdf.open(stream=datos, filetype="pdf") as d:
        n = len(d)
        if not viejo:
            pags = renglones_pdf(d)
            letras = sum(len(r[6]) for p in pags for r in p["renglones"])
            if letras > 150 * n:
                return "pdf", pags, n
    return "escaneo", escaneo(datos), n
