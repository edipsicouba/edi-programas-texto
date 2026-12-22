"""Uso: python -m congreso.principal leer   (PARTE y PARTES reparten los años; LIMITE sirve para probar)"""
import gzip
import hashlib
import json
import os
import re
import time

import pymupdf
from nacl.public import PublicKey, SealedBox

from . import sitio

pymupdf.TOOLS.mupdf_display_errors(False)
AQUI = os.path.dirname(os.path.abspath(__file__))
SALIDA = "salida"


def cifrar(ruta, datos):
    """Los textos salen cifrados: solo los abre quien tiene la clave privada (no está en GitHub)."""
    with open(os.path.join(AQUI, "..", "programas", "clave_publica.txt")) as f:
        caja = SealedBox(PublicKey(bytes.fromhex(f.read().strip())))
    with open(ruta, "wb") as f:
        f.write(caja.encrypt(datos))


def renglones(doc):
    """Por página: [[x0, y0, x1, y1, cuerpo, negrita, texto], ...] en el orden en que están en el archivo."""
    pags = []
    for p in doc:
        filas = []
        for b in p.get_text("dict", flags=pymupdf.TEXT_PRESERVE_WHITESPACE | pymupdf.TEXT_DEHYPHENATE)["blocks"]:
            for r in b.get("lines", []):
                t = "".join(s["text"] for s in r["spans"])
                if not t.strip():
                    continue
                s0 = max(r["spans"], key=lambda s: len(s["text"]))
                x0, y0, x1, y1 = r["bbox"]
                negra = int(bool(s0["flags"] & 16) or bool(re.search("bold|black|heavy", s0["font"], re.I)))
                filas.append([round(x0), round(y0), round(x1), round(y1), round(s0["size"], 1), negra, t])
        pags.append({"ancho": round(p.rect.width), "alto": round(p.rect.height), "renglones": filas})
    return pags


def leer():
    parte, partes = int(os.environ.get("PARTE", 0)), int(os.environ.get("PARTES", 1))
    pedido, limite = os.environ.get("ANIOS", "todos").replace(" ", ""), int(os.environ.get("LIMITE") or 0)
    anios = sitio.ANIOS if pedido in ("", "todos") else [int(x) for x in pedido.split(",")]
    anios = [a for i, a in enumerate(anios) if i % partes == parte]
    os.makedirs(SALIDA, exist_ok=True)
    for a in anios:
        t0, res = time.time(), []
        filas, campos = sitio.listar(a)
        print(a, "tomos:", len(filas), "| evento:", " / ".join(filas[0]["evento"])[:200] if filas else "", flush=True)
        for x in filas[:limite or None]:
            try:
                b = sitio.bajar(a, x["boton"], campos)
                x = dict(x, bytes=len(b), sha256=hashlib.sha256(b).hexdigest())
                if b[:4] != b"%PDF":
                    x["formato"] = "no es pdf"
                else:
                    with pymupdf.open(stream=b, filetype="pdf") as d:
                        x.update(formato="pdf", paginas=len(d), titulo_pdf=(d.metadata or {}).get("title") or "", indice=d.get_toc(simple=True), contenido=renglones(d))
                    x["letras"] = sum(len(r[6]) for p in x["contenido"] for r in p["renglones"])
            except Exception as e:                       # un archivo malo no frena a los demás
                x = dict(x, formato="error", error="%s: %s" % (type(e).__name__, str(e)[:200]))
            print("  %02d %s | %s | %s páginas | %.1f MB | %s letras" % (x["orden"], x["nombre"][:60], x["formato"], x.get("paginas"), x.get("bytes", 0) / 1e6, x.get("letras")), flush=True)
            res.append(json.dumps(x, ensure_ascii=False))
            time.sleep(0.4)
        cifrar(os.path.join(SALIDA, "congreso-%d.bin" % a), gzip.compress("\n".join(res).encode("utf-8"), 9))
        print(a, "listo en %.0f s, %.1f MB cifrados" % (time.time() - t0, os.path.getsize(os.path.join(SALIDA, "congreso-%d.bin" % a)) / 1e6), flush=True)


if __name__ == "__main__":
    leer()
