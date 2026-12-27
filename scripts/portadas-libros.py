#!/usr/bin/env python3
"""Pone la portada real de cada libro (<div class="book-item">) en los artículos de davidmateos.

De dónde sale la portada (8/12/2026): del feed de producto de Casa del Libro en Awin (feed 48869),
campo `aw_image_url`. Es la imagen que Awin sirve a sus afiliados para usarla junto al enlace, en
images2.productserve.com; no se descarga ni se copia nada de Amazon (sus normas lo prohíben sin la API).

Cómo cruza: título del <h3> y autor (lo que queda de la búsqueda de Amazon al quitarle el título)
contra `product_name` y `BooksNL:author` del feed. Solo pone la portada si está seguro:
  · el título entero aparece en el nombre del producto, como palabras completas;
  · el apellido del autor aparece en el autor del feed;
  · fuera packs, estuches, lotes, cuadernos y ediciones en otras lenguas.
Si duda, NO pone nada y lo lista: una portada equivocada es un dato falso.

  python3 scripts/portadas-libros.py --bajar           descarga el feed (65 MB) a /tmp
  python3 scripts/portadas-libros.py                    muestra lo que haría
  python3 scripts/portadas-libros.py --aplicar [fich]   escribe: las páginas nuevas o cambiadas sin subir (o la indicada)
  python3 scripts/portadas-libros.py --todas [--aplicar]  todo el blog (revisar el diff: el feed cambia)
  python3 scripts/portadas-libros.py --sin-book-item [--aplicar]   páginas sin book-item: portada junto al botón
Es idempotente: un libro que ya lleva portada se salta.
"""
import csv, glob, gzip, html, json, os, re, sys, unicodedata, urllib.parse, subprocess

AQUI = os.path.dirname(os.path.abspath(__file__))
FEED = "/tmp/cdl-feed-48869.csv.gz"
CRED = os.path.join(AQUI, "..", "..", "panel", "credenciales.json")
COLS = "ean,product_name,aw_image_url,product_type,stock_status,BooksNL:author"

CSS = (".book-item .book-cover { float: left; width: 84px; height: auto; margin: 0.15rem 1.1rem 0.5rem 0; "
       "border-radius: 4px; box-shadow: 0 2px 6px rgba(0,0,0,.15); background: #fff; }\n"
       ".book-item::after { content: ''; display: block; clear: both; }\n"
       "@media (max-width: 520px) { .book-item .book-cover { width: 64px; margin-right: 0.8rem; } }\n")

MALAS = re.compile(r"\b(pack|estuche|lote|cuaderno|coleccionable|caja|box|cofre|catala|catalan|euskera|galego|"
                   r"gallego|valencia|english|ingles|frances|audiolibro|ebook|postales|calendario|agenda|"
                   r"colorear|colorea|pegatinas|actividades|aprende a dibujar|musical|serie completa|saga completa|"
                   r"obra completa|comic|novela grafica|tome|"
                   # catalán, euskera y gallego (el feed no trae el idioma; se reconocen por palabras)
                   r"i|els|amb|dels|llibres|estoig|missio|vacances|bosc|esquirol|pizzes|dracs|petits|quina|nata|"
                   r"eta|misioa|eskola|pantasma|oihaneko|les|mes|mon|gat|boig|secret|bessones|do|d|kluba|ilargi|istorioa|lehertzeko|barrez|moduko|l|gauerdiko|festa|amulet|album|uhartea|maskoten|pasteis|perigosos)\b")

# Ediciones en otra lengua con el mismo título que la castellana: el nombre no las delata y el feed
# no trae el idioma, así que se vetan por ISBN. Añadir aquí cada una que se cuele (9/12/2026).
ISBN_VETADOS = {
    "9788412382051",  # Anna Kadabra, edición en euskera
    "9788466145343",  # Finis Mundi, Cruïlla (catalán)
    "9788413897400",  # Anna Kadabra 13. Perill a la mansió (catalán)
}
# Bloques de editoriales que solo publican en catalán (Cruïlla = 978-84-661, Estrella Polar = 978-84-1389).
PREFIJOS_VETADOS = ("97884661", "978841389")  # Cruïlla y Estrella Polar

def norm(s):
    s = unicodedata.normalize("NFD", html.unescape(s).lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return " ".join(re.sub(r"[^a-z0-9ñ]+", " ", s).split())

def bajar():
    k = json.load(open(CRED))["awin"]["feed_apikey"]
    url = (f"https://productdata.awin.com/datafeed/download/apikey/{k}/fid/48869/format/csv/language/es/"
           f"delimiter/%2C/compression/gzip/columns/{urllib.parse.quote(COLS, safe='')}/")
    tmp = FEED + ".tmp"
    subprocess.run(["curl", "-s", "-m", "600", "-o", tmp, url], check=True)
    # Awin a veces contesta un JSON de error con otro formato (27/12/2026): no pisar el catálogo bueno.
    if open(tmp, "rb").read(2) != b"\x1f\x8b":
        os.remove(tmp)
        sys.exit("Awin no ha dado el catálogo (error suyo). Repetir más tarde: --bajar y --aplicar.")
    os.replace(tmp, FEED)
    print("Feed descargado en", FEED, os.path.getsize(FEED), "bytes")

def libros(ruta):
    s = open(ruta, encoding="utf-8").read()
    for trozo in s.split('<div class="book-item">')[1:]:
        fin = trozo.find("</p>", trozo.find("book-buy"))
        bloque = trozo[:fin] if fin > 0 else trozo[:1500]
        h3 = re.search(r"<h3>(.*?)</h3>", bloque, flags=re.S)
        k = re.search(r'amazon\.es/s\?k=([^&"]+)', bloque)
        if not h3 or not k:
            continue
        titulo = re.sub(r"<[^>]+>", "", h3.group(1))
        titulo = re.sub(r"^\s*\d+\.\s*", "", titulo).strip()
        consulta = urllib.parse.unquote_plus(html.unescape(k.group(1)))
        yield titulo, consulta

def autor_de(titulo, consulta):
    t, c = norm(titulo), norm(consulta)
    return c[len(t):].strip() if c.startswith(t) else c.replace(t, "").strip()

def cargar(apellidos):
    idx = {}
    with gzip.open(FEED, "rt", encoding="utf-8", errors="replace") as f:
        for r in csv.DictReader(f):
            a = norm(r.get("BooksNL:author", ""))
            if not a or r.get("product_type") != "Libro":
                continue
            toks = set(a.split())
            for ap in apellidos & toks:
                idx.setdefault(ap, []).append(r)
    return idx

def elegir(titulo, autor, idx):
    t = norm(titulo)
    toks = [w for w in autor.split() if len(w) > 2]
    if not t or not toks:
        return None, "sin autor"
    ap = toks[-1]
    cands = []
    for r in idx.get(ap, []):
        n = norm(r["product_name"])
        if MALAS.search(n) or not re.search(r"(^| )" + re.escape(t) + r"( |$)", n):
            continue
        if not r["ean"].startswith(("97884", "97913")):   # solo ediciones españolas
            continue
        if r["ean"] in ISBN_VETADOS or r["ean"].startswith(PREFIJOS_VETADOS):
            continue
        exacto = 0 if n == t else 1
        if exacto and not resto_valido(titulo, r["product_name"]):
            continue
        tomo1 = 0 if re.search(r"(^| )(1|01)( |$)", n[len(t):] if n.startswith(t) else n) else 1
        especial = 1 if re.search(r"edicion|ed |lujo|deluxe|especial|pelicula|ilustrad", n) else 0
        stock = 0 if r["stock_status"] in ("Stock", "Disponibles") else 1
        cands.append((exacto, tomo1, especial, stock, len(n) - len(t), r["product_name"], r))
    if not cands:
        return None, "no está en el feed"
    cands.sort(key=lambda c: c[:6])
    return cands[0][6], f"{len(cands)} candidatos"

def resto_valido(titulo, nombre):
    """Si el producto no se llama igual que el libro, lo que sigue al título tiene que ser el tomo 1
    o un subtítulo («-», «:», «(», «.»). Nació el 16/12/2026: «Diario de Greg» cogía la portada de
    «Diario de Greg 16» y «El Capitán Calzoncillos» la de «…y las aventuras de Superpañal»."""
    t = norm(titulo)
    crudo = html.unescape(nombre).strip()
    # localizar el final del título dentro del nombre crudo, palabra a palabra
    palabras, pos = t.split(), 0
    base = norm(crudo)
    if not base.startswith(t):
        return False                      # el título va en medio: es otro libro que lo contiene
    for w in palabras:
        m = re.search(re.escape(w), unicodedata.normalize("NFD", crudo.lower()).encode("ascii", "ignore").decode()[pos:])
        if not m:
            return False
        pos += m.end()
    resto = crudo[pos:].strip()
    if not resto:
        return True
    if re.match(r"0?1\b", resto):
        return True                       # tomo 1
    return resto[0] in "-–—:(.,"           # subtítulo

def tag_img(r, titulo):
    # Awin deja pedir otro tamaño cambiando w y h (comprobado el 8/12): 2:3, como un libro.
    src = r["aw_image_url"].replace("w=200&h=200", "w=240&h=360")
    return (f'<img class="book-cover" src="{html.escape(src)}" '
            f'alt="Portada de «{html.escape(titulo)}»" width="84" height="126" loading="lazy" decoding="async">')

CSS2 = (".book-buy.con-portada { display: flex; align-items: center; gap: 0.9rem; flex-wrap: wrap; }\n"
        ".book-buy .book-cover { width: 56px; height: auto; border-radius: 3px; "
        "box-shadow: 0 2px 5px rgba(0,0,0,.15); background: #fff; flex: none; }\n")

def sueltos_buy(ruta, idx, aplicar):
    """Páginas sin <div class="book-item">: la portada va dentro del <p class="book-buy">."""
    s = open(ruta, encoding="utf-8").read()
    n = [0, 0]
    def pon(m):
        p = m.group(0)
        n[0] += 1
        if "book-cover" in p:
            return p
        t = re.search(r"Ver (?:«(.*?)»|los libros de (.*?)) en Amazon", p)
        k = re.search(r'amazon\.es/s\?k=([^&"]+)', p)
        if not t or not k:
            return p
        titulo = html.unescape(t.group(1) or t.group(2))
        consulta = urllib.parse.unquote_plus(html.unescape(k.group(1)))
        r, motivo = elegir(titulo, autor_de(titulo, consulta), idx)
        if not r:
            print(f"  --  {ruta} · {titulo} [{autor_de(titulo, consulta)}]: {motivo}")
            return p
        print(f"  OK  {ruta} · {titulo} → {r['product_name']} ({r['ean']}, {motivo})")
        n[1] += 1
        img = tag_img(r, titulo).replace('width="84" height="126"', 'width="56" height="84"')
        return p.replace('<p class="book-buy">', '<p class="book-buy con-portada">' + img, 1)
    s2 = re.sub(r'<p class="book-buy">.*?</p>', pon, s, flags=re.S)
    if s2 != s and ".book-buy .book-cover" not in s2:
        s2 = s2.replace("</style>", CSS2 + "</style>", 1)
    if aplicar and s2 != s:
        open(ruta, "w", encoding="utf-8").write(s2)
    return n

def main():
    if "--bajar" in sys.argv:
        return bajar()
    if "--sin-book-item" in sys.argv:
        pags = [a for a in sys.argv[1:] if a.endswith(".html")] or sorted(
            f for f in glob.glob("blog/*.html") + glob.glob("*.html")
            if 'class="book-buy"' in (c := open(f, encoding="utf-8").read()) and 'class="book-item"' not in c)
        aps = set()
        for f in pags:
            c = open(f, encoding="utf-8").read()
            for p in re.findall(r'<p class="book-buy">.*?</p>', c, flags=re.S):
                t = re.search(r"Ver (?:«(.*?)»|los libros de (.*?)) en Amazon", p); k = re.search(r'amazon\.es/s\?k=([^&"]+)', p)
                if t and k:
                    a = autor_de(html.unescape(t.group(1) or t.group(2)), urllib.parse.unquote_plus(html.unescape(k.group(1)))).split()
                    aps.update(a[-1:])
        idx = cargar(aps)
        tot = [0, 0]
        for f in pags:
            a, b = sueltos_buy(f, idx, "--aplicar" in sys.argv)
            tot[0] += a; tot[1] += b
        print(f"\n{tot[1]} portadas de {tot[0]} botones en {len(pags)} páginas" + ("" if "--aplicar" in sys.argv else " (simulación)"))
        return
    aplicar = "--aplicar" in sys.argv
    sueltos = [a for a in sys.argv[1:] if a.endswith(".html")]
    paginas = sueltos or sorted(f for f in glob.glob("blog/*.html") + glob.glob("*.html")
                                if 'class="book-item"' in open(f, encoding="utf-8").read())
    if not sueltos and "--todas" not in sys.argv:
        # Por defecto, solo páginas nuevas o con cambios sin subir: las publicadas ya están revisadas
        # a ojo y un feed nuevo no debe cambiarlas en silencio (16/12/2026). --todas para barrer el blog.
        st = subprocess.run(["git", "status", "--porcelain", "--", "blog", "."], capture_output=True, text=True).stdout
        vivas = {l[3:].strip().strip('"') for l in st.splitlines()}
        paginas = [f for f in paginas if f in vivas]
        if not paginas:
            print("Ninguna página nueva o cambiada. Para revisar todo el blog: --todas"); return
    todos = {p: list(libros(p)) for p in paginas}
    apellidos = {w for ls in todos.values() for t, c in ls for w in autor_de(t, c).split()[-1:]}
    idx = cargar(apellidos)
    total = puestos = 0
    for p, ls in todos.items():
        s = open(p, encoding="utf-8").read()
        elegidos = {}
        for titulo, consulta in ls:
            total += 1
            r, motivo = elegir(titulo, autor_de(titulo, consulta), idx)
            if r:
                elegidos[titulo] = r
                print(f"  OK  {p} · {titulo} → {r['product_name']} ({r['ean']}, {motivo})")
            else:
                print(f"  --  {p} · {titulo} [{autor_de(titulo, consulta)}]: {motivo}")
        def pon(m):
            nonlocal puestos
            bloque = m.group(0)
            if "book-cover" in bloque:
                return bloque
            h3 = re.search(r"<h3>(.*?)</h3>", bloque, flags=re.S)
            t = re.sub(r"^\s*\d+\.\s*", "", re.sub(r"<[^>]+>", "", h3.group(1))).strip() if h3 else ""
            if t not in elegidos:
                return bloque
            puestos += 1
            return bloque.replace('<div class="book-item">', '<div class="book-item">\n' + tag_img(elegidos[t], t), 1)
        s2 = re.sub(r'<div class="book-item">\s*<h3>.*?</h3>', pon, s, flags=re.S)
        if s2 != s and ".book-item .book-cover" not in s2:
            s2 = s2.replace(".book-item h3 {", CSS + ".book-item h3 {", 1)
        if aplicar and s2 != s:
            open(p, "w", encoding="utf-8").write(s2)
    print(f"\n{puestos} portadas de {total} libros en {len(paginas)} páginas" + ("" if aplicar else " (simulación)"))

if __name__ == "__main__":
    main()
