"""Uso: python -m programas.principal lista | leer | reunir"""
import gzip
import hashlib
import json
import os
import random
import sys
import time

from nacl.public import PublicKey, SealedBox

from . import lectura, sitio

AQUI = os.path.dirname(os.path.abspath(__file__))
SALIDA = "salida"


def cifrar(ruta, datos):
    """Los textos salen cifrados: solo los abre quien tiene la clave privada (no está en GitHub)."""
    with open(os.path.join(AQUI, "clave_publica.txt")) as f:
        caja = SealedBox(PublicKey(bytes.fromhex(f.read().strip())))
    with open(ruta, "wb") as f:
        f.write(caja.encrypt(datos))


def lista():
    pedido = [p for p in os.environ.get("PERIODOS", "todos").replace(" ", "").split(",") if p]
    filas = []
    if pedido == ["faltan"]:                             # los que quedaron sin leer en corridas anteriores
        with open("faltan.json", encoding="utf-8") as f, open("lista.json", "w", encoding="utf-8") as g:
            g.write(f.read())
        return
    for v, t in sitio.periodos():
        a = int(t[:4])
        if "todos" in pedido or t.replace("/", "-") in pedido or ("escaneos" in pedido and a <= 2007) or ("digitales" in pedido and a >= 2008):
            f = sitio.listar(v, t)
            filas += f
            print(t, len(f), flush=True)
            time.sleep(0.3)
    with open("lista.json", "w", encoding="utf-8") as f:
        json.dump(filas, f, ensure_ascii=False)
    print("Programas de la Licenciatura en Psicología en la lista:", len(filas))


def leer():
    t0 = time.time()
    parte, partes = int(os.environ.get("PARTE", 0)), int(os.environ.get("PARTES", 1))
    limite, minutos = int(os.environ.get("LIMITE") or 0), int(os.environ.get("MINUTOS", 320))
    with open("lista.json", encoding="utf-8") as f:
        filas = [x for i, x in enumerate(json.load(f)) if i % partes == parte]
    if limite and limite < len(filas):                   # prueba: una muestra al azar, siempre la misma
        filas = random.Random(7).sample(filas, limite)
    os.makedirs(SALIDA, exist_ok=True)
    cuenta, res = {}, []
    for i, x in enumerate(filas):
        if (time.time() - t0) / 60 > minutos:
            x = dict(x, formato="sin tiempo")
        else:
            t1 = time.time()
            try:
                b = sitio.pedir("GET", x["url"])
                fmt, cont, n = lectura.leer(b, "descarga=" in x["url"])
                x = dict(x, formato=fmt, contenido=cont, paginas=n, bytes=len(b), sha256=hashlib.sha256(b).hexdigest(), segundos=round(time.time() - t1, 1))
            except Exception as e:                       # un archivo malo no frena a los demás
                x = dict(x, formato="error", error="%s: %s" % (type(e).__name__, str(e)[:150]))
            time.sleep(0.15)
        cuenta[x["formato"]] = cuenta.get(x["formato"], 0) + 1
        res.append(json.dumps(x, ensure_ascii=False))
        if i % 25 == 24 or i == len(filas) - 1:
            print("%d de %d, %.0f min, %s" % (i + 1, len(filas), (time.time() - t0) / 60, cuenta), flush=True)
    cifrar(os.path.join(SALIDA, "parte-%02d.bin" % parte), gzip.compress("\n".join(res).encode("utf-8"), 6))


if __name__ == "__main__":
    {"lista": lista, "leer": leer}[sys.argv[1]]()
