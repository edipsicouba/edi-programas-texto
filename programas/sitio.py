"""Lee el Sistema Académico de la Facultad de Psicología (UBA): lista y baja los programas de la Licenciatura en Psicología."""
import html
import re
import time

import requests

BASE = "http://academica.psi.uba.ar/Psi/"
QUIEN = "EDI Psicologia UBA, repositorio de programas (edipsicouba@edipsicouba.net.ar)"
_s = requests.Session()
_s.headers["User-Agent"] = QUIEN


def pedir(metodo, url, intentos=5, **k):
    """Un pedido con reintentos y pausas: el sitio es chico y no hay que apurarlo."""
    ultimo = None
    for i in range(intentos):
        try:
            r = _s.request(metodo, url, timeout=90, **k)
            if r.status_code == 200:
                return r.content
            ultimo = "HTTP %d" % r.status_code
        except requests.RequestException as e:
            ultimo = type(e).__name__
        time.sleep(3 * (i + 1))
    raise RuntimeError(ultimo)


def periodos():
    h = pedir("GET", BASE + "Ope521_.php").decode("latin-1")
    sel = re.search(r"<select[^>]*PLid.*?</select>", h, re.S | re.I).group(0)
    return [(v, t.strip()) for v, t in re.findall(r"value=[\"']?([^\"'\s>]+)[\"']?[^>]*>\s*([^<]*)", sel, re.I) if "/" in t]


def _texto(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def _utf8(s):
    # la página declara latin1, pero los nombres de los escaneos están en UTF-8 (a veces codificados dos veces)
    for _ in range(2):
        if not re.search("[\u00c2\u00c3]", s):
            break
        try:
            s = s.encode("latin-1").decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            break
    return s


def _ruta(s):
    # cada byte tal como lo guarda el sitio
    return "".join(c if re.match(r"[A-Za-z0-9._/-]", c) else "".join("%%%02X" % b for b in c.encode("latin-1", "replace")) for c in s)


def listar(plid, periodo):
    h = pedir("POST", BASE + "Ope521_.php", data={"PLid": plid, "carrera": "PS"}).decode("latin-1")
    m = re.search(r"<div[^>]*\bid=[\"']PS[\"'][^>]*>", h, re.I)
    if not m:
        return []
    zona = h[m.start():]
    fin = re.search(r"<div[^>]*\bid=[\"'](LM|PR|TE|MT)[\"'][^>]*>", zona[10:], re.I)
    if fin:
        zona = zona[:fin.start() + 10]
    filas, vistos = [], set()
    for f in re.split(r"<tr", zona, flags=re.I):
        viejo = re.search(r"href=\"Ver521_\.php\?descarga=([^\"]+)\"", f, re.I)
        nuevo = re.search(r"Ver521_\.php\?catedra=(\d+)(?:&amp;|&)anio=(\d+)(?:&amp;|&)cuatrimestre=(\d+)", f, re.I)
        if not viejo and not nuevo:
            continue
        celdas = [_texto(c) for c in re.findall(r"<td.*?</td>", f, re.S | re.I)]
        if viejo:
            url = BASE + "Ver521_.php?descarga=" + _ruta(viejo.group(1).replace("&amp;", "&"))
            fila = {"codigo": str(int(re.sub(r"\D", "", celdas[0]) or 0)), "materia": _utf8(celdas[1]), "titular": ""}
        else:
            url = BASE + "Ver521_.php?catedra=%s&anio=%s&cuatrimestre=%s" % nuevo.groups()
            fila = {"codigo": nuevo.group(1), "materia": celdas[1], "titular": celdas[2] if len(celdas) > 2 else ""}
        if url in vistos:
            continue
        vistos.add(url)
        fila.update(periodo=periodo.replace("/", "-"), url=url)
        filas.append(fila)
    return filas
