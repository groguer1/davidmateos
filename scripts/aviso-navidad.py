#!/usr/bin/env python3
"""Pone (o quita) en los artículos de libros un aviso hacia la guía de regalos de Navidad (post-20).

  python3 scripts/aviso-navidad.py --poner     antes de «¿Para qué edad…?» o del tercer apartado
  python3 scripts/aviso-navidad.py --quitar    el 7 de enero, junto con la franja de la portada
"""
import glob, re, sys
INI, FIN = "<!-- NAVIDAD-INI -->", "<!-- NAVIDAD-FIN -->"
BLOQUE = (INI + '\n<p style="border:1px solid rgba(0,0,0,.14);border-left:4px solid #a5600f;border-radius:6px;padding:.9rem 1.1rem;margin:1.6rem 0;">'
          '<strong>¿Es para regalar en Navidad o Reyes?</strong> Aquí tienes '
          '<a href="post-20.html" style="color:#a5600f;font-weight:600;">31 libros para regalar a niños y adolescentes, por edades</a>.</p>\n' + FIN + '\n')
FUERA = {"post-20.html", "lecturas-primero-eso.html", "mi-hijo-adolescente-no-quiere-leer.html",
         "libros-para-leer-en-clase-secundaria.html", "post-29.html", "post-27.html"}
n = 0
for f in sorted(glob.glob("blog/*.html")):
    s = open(f, encoding="utf-8").read()
    if "--quitar" in sys.argv:
        s2 = re.sub(re.escape(INI) + r".*?" + re.escape(FIN) + r"\n?", "", s, flags=re.S)
    elif "--poner" in sys.argv:
        if INI in s or f[5:] in FUERA or "book-buy" not in s: continue
        h = [m for m in re.finditer(r"<h2[^>]*>(.*?)</h2>", s, re.S) if m.start() > s.find("<h1")]
        edad = [m for m in h[1:] if re.match(r"¿Para qué edad", m[1])]
        d = (edad or h[2:])[0].start()
        s2 = s[:d] + BLOQUE + s[d:]
    else: sys.exit(__doc__)
    if s2 != s: open(f, "w", encoding="utf-8").write(s2); n += 1
print(n, "artículos")
