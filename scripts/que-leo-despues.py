#!/usr/bin/env python3
"""Genera datos/que-leo-despues.json, los datos del buscador «¿Qué leo después?» (que-leo-despues.html).

Lee los artículos del blog y saca de cada uno:
  · las fichas de libro (`<div class="book-item">`): son las recomendaciones («parecidos»);
  · las listas de una saga en orden (`<li><strong><a …amazon…>`): sirven para reconocer el libro que
    escribe el lector y para llevarle a la saga.
Los enlaces de compra se copian tal cual del artículo (llevan ya el tag de Amazon y el clickref de Awin).

Hay que pasarlo cada vez que se publica o se amplía un artículo de libros (21/12/2026):
    cd davidmateos && python3 scripts/que-leo-despues.py
"""
import html, json, os, re

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
BLOG = os.path.join(RAIZ, 'blog')

def limpio(s):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', s))).strip()

articulos = []
for f in sorted(os.listdir(BLOG)):
    if not f.endswith('.html'):
        continue
    s = open(os.path.join(BLOG, f), encoding='utf-8').read()
    if 'http-equiv="refresh"' in s or 'noindex' in s[:6000]:
        continue
    h1 = re.search(r'<h1[^>]*>(.*?)</h1>', s, re.S)
    if not h1:
        continue
    # Cada libro recomendado tiene un párrafo de compra «book-buy» con «Ver «Título» en Amazon».
    # Vale para los dos formatos del blog: la ficha <div class="book-item"> y el <h3> suelto con
    # <p class="book-buy con-portada"> (post-24 y los que pasaron por portadas-libros.py --sin-book-item).
    libros = []
    for m in re.finditer(r'<p class="book-buy[^"]*">(.*?)</p>', s, re.S):
        p = m.group(1)
        az = re.search(r'href="(https://www\.amazon\.es/[^"]+)"[^>]*>\s*Ver «(.*?)» en Amazon', p, re.S)
        if not az:
            continue
        h3 = s.rfind('<h3', 0, m.start())
        ficha = s.rfind('<div class="book-item">', 0, m.start())
        ini = ficha if ficha != -1 and h3 - ficha < 900 and ficha < h3 else h3
        trozo = s[ini:m.end()] if ini != -1 else p
        meta = re.search(r'<div class="book-meta">(.*?)</div>', trozo, re.S)
        if meta:
            meta = limpio(meta.group(1))
        else:   # «1. Las Crónicas de Narnia — C. S. Lewis»: el autor va detrás de la raya
            t3 = re.search(r'<h3[^>]*>(.*?)</h3>', trozo, re.S)
            meta = limpio(t3.group(1)).split(' — ', 1)[1] if t3 and ' — ' in limpio(t3.group(1)) else ''
        img = re.search(r'<img class="book-cover" src="([^"]+)"', trozo)
        cl = re.search(r'href="(https://www\.awin1\.com/[^"]+)"', p)
        libros.append({'t': limpio(az.group(2)), 'm': meta, 'a': html.unescape(az.group(1)),
                       'c': html.unescape(cl.group(1)) if cl else '', 'i': html.unescape(img.group(1)) if img else ''})
    saga = []
    for li in re.findall(r'<li><strong><a href="(https://www\.amazon\.es/[^"]+)"[^>]*>(.*?)</a></strong>', s, re.S):
        saga.append(limpio(li[1]))
    if not libros and not saga:
        continue
    articulos.append({'u': '/blog/' + f, 'h': limpio(h1.group(1)), 'l': libros, 's': saga})

json.dump(articulos, open(os.path.join(RAIZ, 'datos', 'que-leo-despues.json'), 'w', encoding='utf-8'),
          ensure_ascii=False, separators=(',', ':'))
n = sum(len(a['l']) for a in articulos)
print(f'{len(articulos)} artículos · {n} fichas de libro · {sum(len(a["s"]) for a in articulos)} títulos de saga')
