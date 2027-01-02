#!/usr/bin/env python3
"""Convierte en enlace de Amazon cada título de las listas «en orden» (<ol>/<ul> con <li><strong>Título</strong>).

Nació el 12/12/2026: las páginas de sagas son las de más tráfico y listaban 16, 25 o 30 libros con solo
4-7 botones de compra. Quien busca «boni vs mono 8» quiere ESE libro, no el primero.
Los enlaces son búsquedas de Amazon (nunca ASIN), igual que en enlaces-amazon.py.

  python3 scripts/enlaces-listas.py            muestra lo que haría
  python3 scripts/enlaces-listas.py --aplicar  escribe los cambios
Es idempotente: un título que ya es enlace se salta. Al añadir un libro a una lista, volver a pasarlo.
Al publicar una saga nueva, añadir su fila a SAGAS.
"""
import html, re, sys, urllib.parse
TAG = "letrasespanol-21"
# página: (texto delante del título, texto detrás). El título se busca con esos dos añadidos.
SAGAS = {
 "kika-superbruja-libros-edad": ("", "Knister"),
 "libros-holly-jackson-en-orden": ("", "Holly Jackson"),
 "libros-cronicas-vampiricas-en-orden": ("", "L. J. Smith"),
 "libros-powerless-en-orden": ("", "Lauren Roberts"),
 "libros-una-herencia-en-juego-en-orden": ("", "Jennifer Lynn Barnes"),
 "libros-agus-y-los-monstruos-en-orden": ("Agus y los monstruos", ""),
 "libros-alas-de-fuego-en-orden": ("Alas de fuego", "Tui T. Sutherland"),
 "libros-ana-de-las-tejas-verdes-en-orden": ("", "L. M. Montgomery"),
 "libros-boni-vs-mono-en-orden": ("", ""),
 "libros-como-anna-kadabra": ("Anna Kadabra", ""),
 "libros-como-diario-de-greg": ("Diario de Greg", ""),
 "libros-como-fairy-oak": ("Fairy Oak", ""),
 "libros-como-geronimo-stilton": ("Geronimo Stilton", ""),
 "libros-tea-stilton-en-orden": ("Tea Stilton", ""),
 "libros-como-isadora-moon": ("", ""),
 "libros-como-percy-jackson": ("Percy Jackson", "Rick Riordan"),
 "libros-como-wonder": ("", "R. J. Palacio"),
 "libros-cronicas-de-narnia-en-orden": ("Las crónicas de Narnia", ""),
 "libros-dani-y-evan-en-orden": ("Dani y Evan", ""),
 "libros-enola-holmes-en-orden": ("Enola Holmes", ""),
 "libros-eragon-en-orden": ("", "Christopher Paolini"),
 "libros-escuela-de-monstruos-en-orden": ("Aprender a leer en la Escuela de Monstruos", ""),
 "libros-gatos-guerreros-en-orden": ("Los gatos guerreros", "Erin Hunter"),
 "libros-heartstopper-en-orden": ("", "Alice Oseman"),
 "libros-juegos-del-hambre-en-orden": ("", "Suzanne Collins"),
 "libros-los-compas-en-orden": ("", ""),
 "libros-magic-animals-en-orden": ("Magic Animals", ""),
 "libros-manolito-gafotas-en-orden": ("", "Elvira Lindo"),
 "libros-perro-apestoso-en-orden": ("", "Colas Gutman"),
 "libros-seis-de-cuervos-en-orden": ("", "Leigh Bardugo"),
 "libros-unicornia-en-orden": ("Unicornia", "Ana Punset"),
 "libros-woodwalkers-en-orden": ("", "Katja Brandis"),
 "que-leer-si-le-gusto-los-futbolisimos": ("Los Futbolísimos", ""),
}
# Listas con <strong> que no son libros sueltos (colecciones, ediciones): se reconocen por su comienzo.
# Y los consejos tipo «Si ya tiene muchos», que no son títulos (15/12/2026, se colaron en Tea Stilton).
NO_LIBRO = re.compile(r"^(La adaptación|La novela gráfica|El álbum|Trilogía|Bilogía|Si |Para |(Primera|Segunda|Tercera|Cuarta|Quinta)( y última)? temporada)")
GUIA = '<p class="lista-compra">Toca un título para verlo en Amazon (enlaces de afiliado).</p>\n'
CSS = ('.lista-compra { font-size: 0.88rem; margin: 0 0 0.5rem; }\n'
       'li > strong > a[rel~="sponsored"] { color: #a5600f; text-decoration: underline; }\n')

def procesa(slug, aplicar):
    ruta = f"blog/{slug}.html"; s = open(ruta, encoding="utf-8").read()
    pre, post = SAGAS[slug]; n = 0
    def lista(m):
        nonlocal n
        antes = n
        def li(k):
            nonlocal n
            t = html.unescape(re.sub(r"<[^>]+>", "", k[2])).strip()
            if "<a " in k[2] or NO_LIBRO.match(t): return k[0]
            q = " ".join(x for x in (pre if pre and not t.lower().startswith(pre.lower()) else "", t, post) if x)
            if slug == "libros-heartstopper-en-orden" and m[1] == "ol": q = "Heartstopper " + q
            u = "https://www.amazon.es/s?" + urllib.parse.urlencode({"k": q, "i": "stripbooks", "tag": TAG})
            n += 1
            if not aplicar and n in (1, 2): print("     ", q)
            return f'{k[1]}<strong><a href="{html.escape(u)}" target="_blank" rel="sponsored nofollow noopener">{k[2]}</a></strong>'
        out = re.sub(r"(<li[^>]*>\s*)<strong>(.*?)</strong>", li, m[0], flags=re.S)
        if n - antes and antes == 0 and "lista-compra" not in s: out = GUIA + out
        return out
    ini = s.find("<h1")
    s2 = s[:ini] + re.sub(r"<(ol|ul)[^>]*>.*?</\1>", lambda m: lista(m) if len(re.findall(r"<li[^>]*>\s*<strong>", m[0])) >= 3 else m[0], s[ini:], flags=re.S)
    if n and "lista-compra {" not in s2: s2 = s2.replace("</style>", CSS + "</style>", 1)
    if aplicar and n: open(ruta, "w", encoding="utf-8").write(s2)
    return n

if __name__ == "__main__":
    ap = "--aplicar" in sys.argv; tot = 0
    for g in SAGAS:
        k = procesa(g, ap); tot += k; print(f"{k:3d}  {g}")
    print("TOTAL", tot, "(aplicado)" if ap else "(simulación)")
