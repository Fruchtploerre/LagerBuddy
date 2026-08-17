#!/usr/bin/env python3
"""Inventur Flow test — sends SKUs via textarea and checks results."""
import urllib.request
import http.cookiejar
import urllib.parse
import re

BASE = "https://lager.4maildns.org"
cj = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(
    urllib.request.HTTPCookieProcessor(cj),
    urllib.request.HTTPSHandler(),
)

def get(path):
    resp = opener.open(f"{BASE}{path}")
    return resp.read().decode()

def post_form(path, data_dict):
    body = "&".join(f"{k}={urllib.parse.quote(v)}" for k, v in data_dict.items()).encode()
    req = urllib.request.Request(f"{BASE}{path}", data=body,
                             headers={"Content-Type": "application/x-www-form-urlencoded"})
    resp = opener.open(req)
    return resp.url, resp.read().decode()

# Step 1: Inventur starten
print("=== Step 1: Inventur starten ===")
resp_url, html = post_form("/inventur/start", {})
assert "/inventur/scanner" in resp_url, f"Redirect fehlgeschlagen: {resp_url}"
print(f"  Redirect zu Scanner: OK")

# Step 2: Scanner Seite laden
print("\n=== Step 2: Scanner-Seite ===")
html = get("/inventur/scanner")
checks = {
    "Textarea mit name='skus'": 'name="skus"' in html,
    "Kamera-Bib geladen": "html5-qrcode" in html,
    "Fertig-Auswerten Button": "Fertig" in html and "Auswerten" in html,
}
for label, ok in checks.items():
    print(f"  {'OK' if ok else 'FEHLER'}: {label}")

# Step 3: Post SKUs zum Auswerten
print("\n=== Step 3: SKUs eintragen & auswerten ===")
skus = "4006381333931\n4006381333931\nTEST123"
_, results_html = post_form("/inventur/auswerten", {"skus": skus})

checks = {
    "H1 'Inventur-Auswertung'": "Inventur-Auswertung" in results_html,
    "Button 'Bestand aktualisieren'": "Bestand aktualisieren" in results_html,
    "SKU '4006381333931' im HTML": "4006381333931" in results_html,
    "'Unbekannt' oder 'TEST123':": "Unbekannt" in results_html,
    "Ergebnis-Tabelle vorhanden": "Erfassungsergebnis" in results_html,
    "Differenz-Feld ('differenz'):": '"differenz"' in results_html,
    "alter_bestand-Wert (Badge)": "alter_bestand" not in results_html.lower() or ">4<" in results_html,
}
for label, ok in checks.items():
    print(f"  {'OK' if ok else 'FEHLER'}: {label}")

# Tabelle extrahieren und anzeigen
print("\n=== Ergebnistabelle ===")
table_start = results_html.find('<table')
table_end = results_html.find('</table>') + 8
if table_start >= 0 and table_end > table_start:
    # Finde alle td-Inhalte
    tds = re.findall(r'<td[^>]*>(.*?)</td>', results_html[table_start:table_end], re.DOTALL | re.IGNORECASE)
    clean_tds = [re.sub(r'<[^>]+>', '', t).strip() for t in tds if re.sub(r'<[^>]+>', '', t).strip()]
    
    # Header-Zeile suchen
    header_row = []
    tbody_match = re.search(r'<thead>(.*?)</thead>', results_html[table_start:table_end], re.DOTALL | re.IGNORECASE)
    if tbody_match:
        header_td = re.findall(r'<th[^>]*>(.*?)</th>', tbody_match.group(1), re.DOTALL)
        header_row = [re.sub(r'<[^>]+>', '', h).strip() for h in header_td]
        if header_row:
            print("Header:", " | ".join(header_row))
            print("-" * 80)
    
    for td_text in clean_tds:
        if td_text and td_text not in ["Name", "SKU", "Alter Bestand", "Neuer Bestand", "Differenz", ""]:
            print(f"  {td_text}")

print("\n=== Test abgeschlossen ===")
