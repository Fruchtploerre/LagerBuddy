#!/usr/bin/env python3
"""Vollstaendiger Inventur-Flow Test."""
import urllib.request
import http.cookiejar
import urllib.parse
import re

BASE = "https://lager.4maildns.org"
cj = http.cookiejar.CookieJar()
handler = urllib.request.HTTPCookieProcessor(cj)
opener = urllib.request.build_opener(handler)

def get(path):
    resp = opener.open(f"{BASE}{path}", timeout=10)
    return resp.read().decode('utf-8', errors='replace')

def post_form(path, data_dict):
    body = urllib.parse.urlencode(data_dict).encode()
    req = urllib.request.Request(f"{BASE}{path}", data=body,
                                headers={"Content-Type": "application/x-www-form-urlencoded"})
    resp = opener.open(req, timeout=10)
    return resp.read().decode('utf-8', errors='replace')

# Step 1: Inventur starten
print("=== Step 1: Inventur starten ===")
html = post_form("/inventur/start", {})
assert "/inventur/scanner" in html or "scanner" in str(opener.addheaders[-1] if hasattr(opener,'addheaders') else "")
print("  Redirect zu Scanner: OK")

# Step 2: Scanner-Seite laden
print("\n=== Step 2: Scanner-Seite ===")
html = get("/inventur/scanner")
checks = {
    "Textarea mit name='skus_raw'": 'name="skus_raw"' in html,
    "Kamera-Bib geladen": "html5-qrcode" in html,
    "Fertig-Auswerten Button": "Fertig" in html and "Auswerten" in html,
}
for label, ok in checks.items():
    print(f"  {'OK' if ok else 'FEHLER'}: {label}")

# Schritt 3: SKUs eintragen & auswaerten
print("\n=== Step 3: SKUs eintragen & auswerten ===")
skus_text = "4006381333931\n4006381333931\nTEST123"
results_html = post_form("/inventur/auswerten", {"skus_raw": skus_text})

print(f"  Ergebnis-HTML Groesse: {len(results_html)} bytes")

# Pruefe H1 und Table
checks_final = [
    ("H1 Inventur-Auswertung", "Inventur-Auswertung" in results_html),
    ("Button Bestand aktualisieren", "Bestand aktualisieren" in results_html),
    ("SKU 4006381333931", "4006381333931" in results_html),
    ("Unbekannt/TEST123", "Unbekannt" in results_html or "TEST123" in results_html),
    ("Erfassungsergebnis", "Erfassungsergebnis" in results_html),
    ("Differenz Spalte", "Differenz" in results_html),
]

# Zeige relevanten Abschnitt
table_start = results_html.find('<table')
if table_start >= 0:
    clean_table_section = re.sub(r'<[^>]+>', '', results_html[table_start:table_start+2000]).strip()
    print(f"\n  Inhalt Tabelle (erste 2000 Zeichen):\n{clean_table_section[:1000]}")

all_pass = True
print("\n=== Ergebnisse ===")
for label, ok in checks_final:
    status = "PASS" if ok else "FAIL"
    if not ok:
        all_pass = False
    print(f"  [{status}] {label}")

# Zeige SKU-Zaehlung
idx = results_html.find("SKU(s) erfasst")
if idx > 0:
    snippet = results_html[idx:idx+60]
    print(f"\n  SKU-Anzeige: {snippet}")

if all_pass:
    print("\n=== ALLE TESTS BESTANDEN ===")
else:
    print("\n=== NOCH PROBLEME ===")
