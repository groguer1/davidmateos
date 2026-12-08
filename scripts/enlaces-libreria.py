#!/usr/bin/env python3
"""Añade, junto al «Ver en Amazon» de cada libro, un segundo enlace «en otra librería» (Casa del Libro por Awin).

Prueba empezada el 8/12/2026 en cuatro páginas y ampliada ese mismo día a todas las que llevan Amazon.
Condiciones del programa de Casa del Libro (ver AFILIADOS.md):
  · no se puede usar el nombre «Casa del Libro» en una publicación editorial sin autorización:
    por eso el enlace dice «en otra librería»;
  · el destino es su buscador con título y autor (comprobado en el navegador el 8/12: pinta los
    resultados y conserva el aw_affid / awc de Awin).
El clickref lleva el nombre de la página, para ver en Awin de cuál viene cada clic.

  python3 scripts/enlaces-libreria.py            muestra lo que haría
  python3 scripts/enlaces-libreria.py --aplicar  escribe los cambios
Es idempotente: un libro que ya lleva el enlace se salta.
"""
import glob, html, re, sys, urllib.parse

# Desde el 8/12/2026, todos los artículos con botón de Amazon (la prueba empezó en cuatro).
PAGINAS = sorted(f for f in glob.glob("blog/*.html") + glob.glob("*.html")
                 if 'class="book-buy"' in open(f, encoding="utf-8").read())
AVISO_VIEJO = ('<p class="aviso-afiliado">En calidad de Afiliado de Amazon, obtengo ingresos por las compras '
               'adscritas que cumplen los requisitos aplicables.</p>')
AVISO_NUEVO = AVISO_VIEJO[:-4] + ' Los enlaces «en otra librería» también son de afiliado.</p>'

def enlace(consulta, ref):
    destino = "https://www.casadellibro.com/?query=" + urllib.parse.quote(consulta)
    url = ("https://www.awin1.com/cread.php?awinmid=21491&awinaffid=3033279&clickref=" + ref +
           "&ued=" + urllib.parse.quote(destino, safe=""))
    return (f' · <a href="{html.escape(url)}" target="_blank" '
            f'rel="sponsored nofollow noopener">en otra librería →</a>')

def procesa(ruta, aplicar):
    s = open(ruta, encoding="utf-8").read()
    ref = "dm-" + ruta.split("/")[-1].replace(".html", "")
    n = 0
    def pon(m):
        nonlocal n
        p = m.group(0)
        if "awin1.com" in p:
            return p
        k = re.search(r'[?&]k=([^&"]+)', html.unescape(p))
        if not k:
            return p
        n += 1
        consulta = urllib.parse.unquote_plus(k.group(1))
        return p[:-len("</p>")] + enlace(consulta, ref) + "</p>"
    s2 = re.sub(r'<p class="book-buy">.*?</p>', pon, s, flags=re.S)
    if n and AVISO_VIEJO in s2:
        s2 = s2.replace(AVISO_VIEJO, AVISO_NUEVO)
    print(f"{ruta}: {n} enlaces")
    if aplicar and s2 != s:
        open(ruta, "w", encoding="utf-8").write(s2)

if __name__ == "__main__":
    for p in PAGINAS:
        procesa(p, "--aplicar" in sys.argv)
