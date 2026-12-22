"""Lee la web de memorias del congreso de la Facultad de Psicología (UBA): lista y baja los tomos de cada año."""
import html
import re
import time

import requests

BASE = "https://jimemorias.psi.uba.ar/index.aspx"
QUIEN = "EDI Psicologia UBA, repositorio de memorias del congreso (edipsicouba@edipsicouba.net.ar)"
ANIOS = list(range(2005, 2027))
_s = requests.Session()
_s.headers["User-Agent"] = QUIEN


def pedir(metodo, url, intentos=5, **k):
    """Un pedido con reintentos y pausas: el sitio es chico y no hay que apurarlo."""
    ultimo = None
    for i in range(intentos):
        try:
            r = _s.request(metodo, url, timeout=180, **k)
            if r.status_code == 200:
                return r.content
            ultimo = "HTTP %d" % r.status_code
        except requests.RequestException as e:
            ultimo = "%s: %s" % (type(e).__name__, str(e)[:160])
        time.sleep(3 * (i + 1))
    raise RuntimeError(ultimo)


def _texto(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def listar(a):
    """Tomos de un año: [{anio, orden, id, nombre, evento, boton}], y los campos ocultos que pide el formulario."""
    h = pedir("GET", BASE, params={"anio": a}).decode("utf-8", "replace")
    campos = {}
    for t in re.findall(r"<input[^>]*>", h, re.I):
        n, v = re.search(r'name="([^"]*)"', t), re.search(r'value="([^"]*)"', t)
        if n and re.search(r'type="hidden"', t, re.I):
            campos[html.unescape(n.group(1))] = html.unescape(v.group(1)) if v else ""
    ev = re.search(r">\s*Investigaciones\s*<(.*?)>\s*Memorias\s*<", h, re.S | re.I)
    evento = [x for x in (_texto(p) for p in re.split(r"<br\s*/?>|</p>|</div>|</h\d>|</span>|</li>", "<" + ev.group(1) + ">")) if x] if ev else []
    filas = []
    for f in re.split(r"<tr\b", h, flags=re.I)[1:]:
        f = f.split("</tr>")[0]
        b = re.search(r"__doPostBack\('([^']+lbVerArchivo)'", html.unescape(f))
        if not b:
            continue
        i = campos.get(b.group(1).replace("lbVerArchivo", "idDigidoc"), "")
        celdas = [_texto(c) for c in re.findall(r"<td.*?</td>", f, re.S | re.I)]
        filas.append({"anio": a, "orden": len(filas) + 1, "id": i, "nombre": celdas[-1] if celdas else "", "evento": evento, "boton": b.group(1)})
    return filas, campos


def bajar(a, boton, campos):
    """El sitio manda el PDF y no avisa que terminó: se corta cuando el archivo está entero y pasan 8 segundos sin datos."""
    d, ultimo = dict(campos, __EVENTTARGET=boton, __EVENTARGUMENT=""), None
    for i, espera in enumerate((8, 30, 90, 180)):
        b = b""
        try:
            with _s.post(BASE, params={"anio": a}, data=d, stream=True, timeout=(30, espera), headers={"Accept-Encoding": "identity"}) as r:
                if r.status_code != 200:
                    raise RuntimeError("HTTP %d" % r.status_code)
                while True:
                    try:
                        c = r.raw._fp.read1(1 << 16)     # lo que haya llegado, sin esperar a llenar el pedazo
                    except OSError:                       # pasaron `espera` segundos sin datos
                        break
                    if not c:
                        break
                    b += c
            if b[:4] == b"%PDF" and b"%%EOF" in b[-2048:]:
                return b
            ultimo = "incompleto (%d bytes)" % len(b)
        except (requests.RequestException, RuntimeError) as e:
            ultimo = "%s: %s" % (type(e).__name__, str(e)[:120])
        time.sleep(3 * (i + 1))
    raise RuntimeError(ultimo)
