#!/usr/bin/env python3
"""DB leeren."""
import urllib.request, urllib.error

BASE = "http://127.0.0.1:9100"

# Hole Artikel-Liste
html = urllib.request.urlopen(BASE + "/artikel").read()
ids = []
import re
for m in re.findall(b'href="/artikel/(\\d+)/edit"', html):
    ids.append(m.decode())
print(f"Gefundene IDs: {ids}")

for i in ids:
    try:
        req = urllib.request.Request(f"{BASE}/artikel/{i}/loeschen", method="POST", data=b"", headers={})
        resp = urllib.request.urlopen(req)
        print(f"Geloescht: /artikel/{i}")
    except urllib.error.HTTPError as e:
        print(f"Fehler bei {i}: HTTP {e.code} - {e.read().decode('utf-8', errors='replace')[:200]}")

# Nochmal prüfen
html2 = urllib.request.urlopen(BASE + "/artikel").read()
remaining = len(re.findall(b'href="/artikel/(\\d+)/edit"', html2))
print(f"Noch verbleibende Artikel: {remaining}")
if remaining == 0 and b'article' not in html2.lower():
    print("DB ist leer!")
