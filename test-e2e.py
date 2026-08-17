#!/usr/bin/env python3
"""Lager-App E2E Tests — Dynamische IDs."""
import urllib.request, urllib.parse, urllib.error, sys, re

BASE = "http://127.0.0.1:9100"
errors = 0

def get(path, label):
    try:
        resp = urllib.request.urlopen(BASE + path)
        data = resp.read()
        print(f"OK   {label} (HTTP {resp.status})")
        return data
    except Exception as e:
        print(f"FAIL {label}: {e}")
        return None

def post_form(url, fields, label):
    data = urllib.parse.urlencode(fields).encode()
    req = urllib.request.Request(url, data=data, method="POST", headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        resp = urllib.request.urlopen(req)
        print(f"OK   {label} -> {resp.status}")
        return True, resp.read()
    except urllib.error.HTTPError as e:
        err = e.read().decode('utf-8', errors='replace')[:300]
        print(f"FAIL {label} -> HTTP {e.code} | {err[:150]}")
        return False, None

def check(label, cond, msg=""):
    global errors
    if cond:
        print(f"     PASS {msg or label}")
    else:
        print(f"     FAIL: {msg or label}")
        errors += 1

def find_article_id(html):
    m = re.findall(b'href="/artikel/(\\d+)/edit"', html)
    return [x.decode() for x in m]

print("=" * 60)
print("LAGER-APP E2E TESTS")
print("=" * 60)

# -- Seite: leer --
h = get("/", "Dashboard / (leer)")
check("title_present", h and b"<title>" in h, "Title im HTML")

get("/artikel", "/artikel (Liste)")
neu_html = get("/artikel/neu", "/artikel/neu (Formular)")
check("form_tag", neu_html and b'method="post"' in neu_html)

# -- 1. Artikel anlegen --
success1, _ = post_form(f"{BASE}/artikel/neu", {
    "name": "Schraube M6x20", "sku": "SCH-M6-020",
    "menge": "50", "mindestbestand": "10",
    "lagerort": "Regal A3", "preis": "0.15", "notiz": "Selbstschneidend"
}, "POST /artikel/neu")
if not success1:
    errors += 1

# ID des Artikels holen
html_list = get("/artikel", "Artikel-Liste (nach POST 1)")
ids1 = find_article_id(html_list)
id1 = ids1[0] if ids1 else None
if ids1:
    check("id_found", len(id1) > 0, f"Artikel-ID: {id1}")
else:
    print("     FAIL Keine IDs in Liste!")
    errors += 1

# -- Detail (dynamische ID) --
if id1:
    h1 = get(f"/artikel/{id1}", f"Detail /artikel/{id1}")
    if h1:
        check("detail_name", b"Schraube M6x20" in h1, "Name im Detail sichtbar")
        check("detail_sku", b"SCH-M6-020" in h1, "SKU im Detail sichtbar")
    else:
        errors += 2

# -- Dashboard nach POST --
h_dash = get("/", "Dashboard nach POST")
if h_dash:
    check("dash_name", b"Schraube M6x20" in h_dash, "Name im Dashboard sichtbar")
    check("dash_badge", b"badge-ok" in h_dash, "Grüner Mengen-Badge")
else:
    errors += 2

# -- QR-Code (dynamisch) --
if id1:
    try:
        qr = urllib.request.urlopen(f"{BASE}/artikel/{id1}/qr").read()
        png = qr[:4] == b'\x89PNG'
        s = f"PASS QR-Code: PNG({len(qr)} B)" if png else f"FAIL QR: {len(qr)} B"
        print(f"     {s}")
        if not png: errors += 1
    except Exception as e:
        print(f"     FAIL QR: {e}"); errors += 1

# -- Barcode (dynamisch) --
if id1:
    try:
        bc = urllib.request.urlopen(f"{BASE}/artikel/{id1}/barcode").read()
        png = bc[:4] == b'\x89PNG'
        s = f"PASS Barcode: PNG({len(bc)} B)" if png else f"FAIL Barcode: {len(bc)} B"
        print(f"     {s}")
        if not png: errors += 1
    except Exception as e:
        print(f"     FAIL Barcode: {e}"); errors += 1

# -- Etikett (dynamisch) --
if id1:
    h_et = get(f"/artikel/{id1}/etikett", f"Etikett /artikel/{id1}/etikett")
    if h_et:
        check("etag_qr", ('/artikel/' + id1 + '/qr').encode() in h_et, "QR-Bildlink")
        check("etag_bc", ('/artikel/' + id1 + '/barcode').encode() in h_et, "Barcode-Bildlink")
        check("etag_print", b'window.print' in h_et, "Print-Button")
    else:
        errors += 3

# -- Warning-Artikel anlegen --
ok_warn, _ = post_form(f"{BASE}/artikel/neu", {
    "name": "Klebebänder 5cm", "sku": "KL-BA-005",
    "menge": "2", "mindestbestand": "10",
    "lagerort": "Regal B1", "preis": "4.99", "notiz": ""
}, "POST Warning-Artikel")
if not ok_warn: errors += 1

hw = urllib.request.urlopen(BASE + "/").read()
check("warn_yellow", b"badge-warning" in hw, "Warning-Badge gelb")

# -- Loeschen --
html_after_warn = urllib.request.urlopen(BASE + "/artikel").read()
ids_all = find_article_id(html_after_warn)
for i in ids_all:
    try:
        req = urllib.request.Request(f"{BASE}/artikel/{i}/loeschen", method="POST", data=b"", headers={})
        resp = urllib.request.urlopen(req)
        print(f"OK   DELETE /artikel/{i}")
    except urllib.error.HTTPError as e:
        print(f"FAIL DELETE /artikel/{i} -> {e.code}")
        errors += 1

# -- Ergebnis --
ha = urllib.request.urlopen(BASE + "/artikel").read().decode('utf-8', errors='replace')
check("db_empty", 'Schraube M6x20' not in ha and 'Klebebänder' not in ha, "DB leer nach Loeschungen")
check("no_warns", 'badge-warning' not in ha, "Keine Warnings mehr")

print()
print("=" * 60)
print(f"ERGEBNIS: {'ALLE BESTANDEN' if errors == 0 else str(errors) + ' FEHLER'}")
print("=" * 60)
sys.exit(errors)
