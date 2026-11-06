#!/usr/bin/env python3
"""Build a fully themed index.html from your ORIGINAL index.html.

Usage:  python apply_theme.py index.html [pastrovoice-theme.html] [out.html]
Default output: index.themed.html (your original is never modified).

It copies your file byte for byte and makes exactly three insertions, so no
script is retyped and no functionality can change:
  1. Theme CSS (Block A) goes after the first </style>.
  2. The <header> inside <aside id="filters"> is replaced with the logo header (Block B).
  3. A favicon (Block C) goes before </head>.

LIMITATION: it matches your current markup. If you restructure the header or
add a second <style> before the main one, check the printed summary.
"""
import re, sys, pathlib

src = pathlib.Path(sys.argv[1])
theme = pathlib.Path(sys.argv[2] if len(sys.argv) > 2 else "pastrovoice-theme.html")
out = pathlib.Path(sys.argv[3] if len(sys.argv) > 3 else "index.themed.html")

parts = re.split(r"<!-- =+ BLOCK ([ABC])[^\n]*=+ -->", theme.read_text(encoding="utf-8"))
blocks = {parts[i]: parts[i + 1].strip() for i in range(1, len(parts) - 1, 2)}
assert set(blocks) == {"A", "B", "C"}, "theme file blocks not found"

html = src.read_text(encoding="utf-8")
if 'id="pv-theme"' in html:
    sys.exit("Theme already applied to this file.")

html, n1 = re.subn(r"</style>", lambda m: "</style>\n" + blocks["A"], html, count=1)
html, n2 = re.subn(
    r'(<aside id="filters">\s*)<header>.*?</header>',
    lambda m: m.group(1) + blocks["B"], html, count=1, flags=re.S)
html, n3 = re.subn(r"</head>", lambda m: blocks["C"] + "\n  </head>", html, count=1)

print(f"css inserted: {n1}, header replaced: {n2}, favicon added: {n3}")
if not (n1 and n2 and n3):
    sys.exit("One insertion did not match; nothing written.")
out.write_text(html, encoding="utf-8")
print("wrote", out)
