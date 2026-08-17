#!/usr/bin/env python3
"""Debug Inventur auf dem Server direkt."""
from main import app, db_session
from starlette.testclient import TestClient

client = TestClient(app)

# Step 1: POST inventur/start
print("=== Step 1: POST /inventur/start ===")
resp = client.post("/inventur/start")
print(f"  Status: {resp.status_code}, URL: {resp.url}")
assert "/scanner" in str(resp.url), f"Redirect failed: {resp.url}"
print("  OK")

# Step 2: GET scanner
print("\n=== Step 2: GET /inventur/scanner ===")
resp = client.get("/inventur/scanner")
html = resp.text
print(f"  Status: {resp.status_code}")
checks = {
    "Textarea name='skus'": 'name="skus"' in html,
    "Kamera-Bib": "html5-qrcode" in html,
    "Fertig Button": "Fertig" in html and "Auswerten" in html,
}
for label, ok in checks.items():
    print(f"  {'OK' if ok else 'FAIL'}: {label}")

# Step 3: POST auswerten
print("\n=== Step 3: POST /inventur/auswerten ===")
skus = "4006381333931\n4006381333931\nTEST123"
form_data = {"skus": skus}
print(f"  Form data: {form_data}")
print(f"  Body: skus={repr(skus)}")

resp = client.post("/inventur/auswerten", data=form_data)
results_html = resp.text
print(f"  Status: {resp.status_code}")
print(f"  HTML length: {len(results_html)}")

# Look for results in the HTML
import re
clean = re.sub(r'<script[^>]*>.*?</script>', '', results_html, flags=re.DOTALL | re.IGNORECASE)
clean = re.sub(r'<style[^>]*>.*?</style>', '', clean, flags=re.DOTALL | re.IGNORECASE)

print("\n  Searching for results...")
if "<table" in clean.lower():
    table_start = clean.lower().find("<table")
    table_end = clean.rfind("</table>") + 8
    table_content = clean[table_start:table_end]
    # Get text content of table
    text_only = re.sub(r'<[^>]+>', '', table_content).strip()
    print(f"\n  TABLE CONTENT:")
    print(f"    {text_only}")
else:
    print("\n  NO TABLE FOUND!")
    # Show what's around the key phrase
    idx = clean.find("erfasst")
    if idx > 0:
        snippet = clean[max(0, idx-200):idx+300]
        print(f"\n  SNIPPET:\n{snippet}")

# Also show any td elements
all_tds = re.findall(r'<td[^>]*>(.*?)</td>', clean[:5000], re.DOTALL | re.IGNORECASE)
if all_tds:
    print(f"\n  TD contents (first 10):")
    for t in all_tds[:10]:
        text = re.sub(r'<[^>]+>', '', t).strip()
        if text:
            print(f"    - {repr(text)}")
else:
    print("\n  No <td> tags found in first 5000 chars")

print("\n=== Validation ===")
tests = [
    ("H1 Inventur-Auswertung", "Inventur-Auswertung" in results_html),
    ("Button Bestand aktualisieren", "Bestand aktualisieren" in results_html),
    ("SKU 4006381333931", "4006381333931" in results_html),
    ("Unbekannt or TEST123", "Unbekannt" in results_html or "TEST123" in results_html),
    ("Erfassungsergebnis", "Erfassungsergebnis" in results_html),
    ("Differenz column", "Differenz" in results_html),
]
for label, ok in tests:
    print(f"  {'PASS' if ok else 'FAIL'}: {label}")
