#!/usr/bin/env python3
"""Inventur Flow Test - detailed debug with print statements."""
import urllib.request
import http.cookiejar
import urllib.parse
import re

BASE = "http://10.0.0.240:9100"
cj = http.cookiejar.CookieJar()
handler = urllib.request.HTTPCookieProcessor(cj)
opener = urllib.request.build_opener(handler)

def post_form(path, data_dict):
    body = urllib.parse.urlencode(data_dict).encode()
    req = urllib.request.Request(f"{BASE}{path}", data=body,
                                headers={"Content-Type": "application/x-www-form-urlencoded"})
    print(f"  Body bytes: {body}")
    try:
        resp = opener.open(req, timeout=10)
        html = resp.read().decode('utf-8', errors='replace')
        print(f"  Response: {resp.status}, URL={resp.url}")
        return resp.url, html
    except Exception as e:
        import traceback
        print(f"  ERROR: {e}")
        traceback.print_exc()
        return "", ""

print("=== Step 1: Inventur starten ===")
final_url, _ = post_form("/inventur/start", {})
assert "/inventur/scanner" in final_url
print("  OK")

print("\n=== Step 2: Scanner-Seite ===")
html = urllib.request.urlopen(f"{BASE}/inventur/scanner").read().decode()
checks = {
    "Textarea name='skus'": 'name="skus"' in html,
    "Kamera-Bib geladen": "html5-qrcode" in html,
    "Fertig-Auswerten Button": "Fertig" in html and "Auswerten" in html,
}
for label, ok in checks.items():
    print(f"  {'OK' if ok else 'FAIL'}: {label}")

print("\n=== Step 3: SKUs eintragen & auswerten ===")
skus_text = "4006381333931\n4006381333931\nTEST123"
encoded_body = f"skus={urllib.parse.quote(skus_text)}"
print(f"  Encoded body: {encoded_body}")
_, results_html = post_form("/inventur/auswerten", {"skus": skus_text})

print(f"\n  Result size: {len(results_html)} bytes")

# Check for table
table_start = results_html.find('<table')
table_end = results_html.find('</table>') + 8
if table_start >= 0 and table_end > table_start:
    table_content = results_html[table_start:table_end]
    clean_table = re.sub(r'<[^>]+>', '', table_content).strip()
    print(f"\n  Table content:")
    print(f"    {clean_table}")
else:
    print("\n  NO TABLE FOUND!")
    # Show context around "Skus erfasst"
    idx = results_html.find("erfasst")
    if idx > 0:
        print(f"\n  Context:\n{results_html[max(0,idx-200):idx+500]}")

print("\n=== Validation ===")
tests = [
    ("H1 Inventur-Auswertung", "Inventur-Auswertung" in results_html),
    ("Button Bestand aktualisieren", "Bestand aktualisieren" in results_html),
    ("SKU 4006381333931", "4006381333931" in results_html),
    ("Unbekannt/TEST123", "Unbekannt" in results_html or "TEST123" in results_html),
    ("Erfassungsergebnis", "Erfassungsergebnis" in results_html),
]
for label, ok in tests:
    print(f"  {'PASS' if ok else 'FAIL'}: {label}")
