"""Lager-App — FastAPI mit SQLite, Jinja2 und Tailwind."""
import io
import re
from collections import Counter
from datetime import datetime
import qrcode
import barcode
from barcode.writer import ImageWriter
from fastapi import FastAPI, Form, Request, HTTPException, Query
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
import secrets
import os

# Übersetzungen DE/EN
_T = {
    "Dashboard": ["Dashboard", "Dashboard"],
    "Artikel": ["Articles", "Articles"],
    "Inventur": ["Inventory", "Inventory"],
    "Suchen…": ["Search…", "Search…"],
    "Neuer Artikel": ["New Article", "New Article"],
    "Alle anzeigen": ["Show all", "Show all"],
    "Speichern": ["Save", "Save"],
    "Abbrechen": ["Cancel", "Cancel"],
    "Löschen": ["Delete", "Delete"],
    "Bearbeiten": ["Edit", "Edit"],
    "Etikett": ["Label", "Label"],
    "QR-Code": ["QR Code", "QR Code"],
    "Drucken": ["Print", "Print"],
    "Bestand": ["Stock", "Stock"],
    "Min. Bestand": ["Min. Stock", "Min. Stock"],
    "Name": ["Name", "Name"],
    "SKU": ["SKU", "SKU"],
    "Preis": ["Price", "Price"],
    "Lagerort": ["Location", "Location"],
    "Notiz": ["Note", "Note"],
    "Gesamt-Menge": ["Total Qty", "Total Qty"],
    "Niederbestand": ["Low Stock", "Low Stock"],
    "Lagerwert": ["Stock Value", "Stock Value"],
    "Menge": ["Quantity", "Quantity"],
    "Zurück": ["Back", "Back"],
    "Weiter scannen": ["Continue scanning", "Continue scanning"],
    "Fertig — Auswerten": ["Done — Evaluate", "Done — Evaluate"],
    "Bestand aktualisieren": ["Update stock", "Update stock"],
    "Auswertung": ["Evaluation", "Evaluation"],
    "Scannen": ["Scanning", "Scanning"],
    "Nachbestellen": ["Reorder", "Reorder"],
    "Details": ["Details", "Details"],
    "Ja, aktualisieren": ["Yes, update", "Yes, update"],
    "Artikel bearbeiten": ["Edit Article", "Edit Article"],
    "Neuen Artikel anlegen": ["New Article", "New Article"],
    "Alter Bestand": ["Old Stock", "Old Stock"],
    "Neuer Bestand (Scans)": ["New Stock (Scans)", "New Stock (Scans)"],
    "Differenz": ["Difference", "Difference"],
    "Esc": ["Esc", "Esc"],
    "Aktualisieren": ["Update", "Update"],
    "Niederbestand-Filter": ["Low Stock Filter", "Low Stock Filter"],
    "Artikel löschen": ["Delete Article", "Delete Article"],
    "Ja, löschen": ["Yes, delete", "Yes, delete"],
    "Möchtest du": ["Do you really want to", "Do you really want to"],
    "wirklich unwiderruflich löschen?": ["permanently delete?", "permanently delete?"],
    "SKU-Felder": ["SKU Fields", "SKU Fields"],
    "So funktioniert's:": ["How it works:", "How it works:"],
    "Massen-Scan:": ["Batch scan:", "Batch scan:"],
    "Barcode-Scanner an die Artikel halten – Skus landen automatisch im Textfeld.": ["Hold barcode scanner to items – SKUs are added automatically.", "Hold barcode scanner to items – SKUs are added automatically."],
    "Manuell:": ["Manual:", "Manual:"],
    "Einfach direkt tippen (eine SKU pro Zeile).": ["Just type (one SKU per line).", "Just type (one SKU per line)."],
    "Auswerten:": ["Evaluate:", "Evaluate:"],
    "App zählt selbst, zeigt Ergebnis + Differenz.": ["App counts automatically, shows result + difference.", "App counts automatically, shows result + difference."],
    "Erfassungsergebnis": ["Scan Result", "Scan Result"],
    "Prüfe die erfassten Mengen.": ["Review the recorded quantities.", "Review the recorded quantities."],
    "SKUs erfasst": ["SKUs recorded", "SKUs recorded"],
    "SKUs per Barcode-Scanner einscannen, eintippen oder einfgen — eine SKU pro Zeile.": ["Scan SKUs with barcode scanner, type or paste — one SKU per line.", "Scan SKUs with barcode scanner, type or paste — one SKU per line."],
    "Die App zählt am Ende automatisch, wie oft jede SKU vorkommt ( = neuer Bestand).": ["The app automatically counts how often each SKU appears (= new stock).", "The app automatically counts how often each SKU appears (= new stock)."],
    "SKU-Nummern hier eingeben, scannen oder einfgen...": ["Enter SKU numbers, scan or paste...", "Enter SKU numbers, scan or paste..."],
    "Zurück zum Dashboard": ["Back to Dashboard", "Back to Dashboard"],
    "Inventur starten": ["Start Inventory", "Start Inventory"],
    "Eine SKU pro Zeile.": ["One SKU per line.", "One SKU per line."],
}
def __(text, lang="de"):
    # Keys im Dict sind die deutschen Texte
    if lang == "de":
        return text
    e = _T.get(text)
    return e[1] if e and len(e) > 1 else text

def parse_skus(text: str) -> list[str]:
    """SKU-Text parsen: Trennzeichen (Zeilenumbruch, Komma, Tab, Semikolon, Pipe, Leerzeichen) ersetzen,
    dann evtl. aneinandergehaengte EAN-Codes (13er- oder 8er-Bloecke) splitten. Leere ignorieren."""
    if not text:
        return []
    cleaned = re.sub(r'[\r\n,;|\t ]+', '\n', text)
    parts = [s.strip() for s in cleaned.split('\n') if s.strip()]
    # Aneinandergehaengte Codes: nur Ziffern + keine Trenner + Laenge ist Vielfaches von 13 oder 8
    if len(parts) == 1 and parts[0].isdigit():
        s = parts[0]
        if len(s) % 13 == 0 and len(s) >= 26:
            return [s[i:i+13] for i in range(0, len(s), 13)]
        if len(s) % 8 == 0 and len(s) >= 16:
            return [s[i:i+8] for i in range(0, len(s), 8)]
    return parts

from models import init_db, db_session

# App initialisieren
app = FastAPI(title="LagerBuddy")
app.add_middleware(SessionMiddleware, secret_key=os.environ.get("SECRET_KEY", secrets.token_hex(32)))
app.mount("/static", StaticFiles(directory="/app/app/static"), name="static")
templates = Jinja2Templates(directory="/app/app/templates")
# Euro-Format-Filter (DE: Komma statt Punkt)
templates.env.filters["euro"] = lambda v: f"{v:,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")
templates.env.filters["t"] = __
templates.env.globals["now_year"] = datetime.now().year

# Datenbank initialisieren
init_db()


# --- Dashboard --------------------------------------------------------
@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    with db_session() as conn:
        rows = conn.execute(
            "SELECT * FROM artikel ORDER BY name"
        ).fetchall()
        articles = []
        warnings = []
        for r in rows:
            row = dict(r)
            if row["menge"] <= row["mindestbestand"]:
                warnings.append(row)
            articles.append(row)
    return templates.TemplateResponse("index.html", {
        "request": request, "lang": request.session.get("lang", "de"),
        "articles": articles,
        "warnings": warnings,
        "total_menge": sum(a["menge"] for a in articles),
        "gesamt_wert": sum(a["menge"] * a["preis"] for a in articles),
    })


# --- Artikel-Liste ----------------------------------------------------
@app.get("/artikel", response_class=HTMLResponse)
async def artikel_liste(request: Request, filter: str = ""):
    with db_session() as conn:
        if filter == "niederbestand":
            rows = conn.execute(
                "SELECT * FROM artikel WHERE menge <= mindestbestand ORDER BY name"
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM artikel ORDER BY name"
            ).fetchall()
    articles = [dict(r) for r in rows]
    return templates.TemplateResponse("artikel.html", {
        "request": request, "lang": request.session.get("lang", "de"),
        "articles": articles,
        "filter": filter,
    })


# --- Neu-Anlage -------------------------------------------------------
@app.get("/artikel/neu", response_class=HTMLResponse)
async def artikel_neu_form(request: Request):
    return templates.TemplateResponse("artikel_neu.html", {"request": request, "lang": request.session.get("lang", "de")})

@app.post("/artikel/neu")
async def artikel_neu_submit(
    request: Request,
    name: str = Form(""),
    sku: str = Form(""),
    menge: int = Form(0),
    mindestbestand: int = Form(0),
    lagerort: str = Form(""),
    preis: float = Form(0.0),
    notiz: str = Form(""),
):
    errors = {}
    if not name.strip():
        errors["name"] = "Name ist Pflicht."
    if not sku.strip():
        errors["sku"] = "SKU ist Pflicht."
    if errors:
        return templates.TemplateResponse("artikel_neu.html", {
            "request": request, "name": name, "sku": sku, "lang": request.session.get("lang", "de"),
            "menge": menge, "mindestbestand": mindestbestand,
            "lagerort": lagerort, "preis": preis, "notiz": notiz,
            "errors": errors,
        })
    with db_session() as conn:
        conn.execute(
            "INSERT INTO artikel (name, sku, menge, mindestbestand, lagerort, preis, notiz) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (name.strip(), sku.strip(), menge, mindestbestand, lagerort.strip(),
             round(preis, 2), notiz.strip())
        )
    return RedirectResponse("/artikel", status_code=303)


# --- Bearbeiten -------------------------------------------------------
@app.get("/artikel/{item_id}/edit", response_class=HTMLResponse)
async def artikel_bearbeiten_form(request: Request, item_id: int):
    with db_session() as conn:
        row = conn.execute("SELECT * FROM artikel WHERE id=?", (item_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Artikel nicht gefunden.")
    return templates.TemplateResponse("artikel_edit.html", {"request": request, "lang": request.session.get("lang", "de"), "article": dict(row)})

@app.post("/artikel/{item_id}/edit")
async def artikel_bearbeiten_submit(
    request: Request, item_id: int,
    name: str = Form(""),
    sku: str = Form(""),
    menge: int = Form(0),
    mindestbestand: int = Form(0),
    lagerort: str = Form(""),
    preis: float = Form(0.0),
    notiz: str = Form(""),
):
    with db_session() as conn:
        existing = conn.execute("SELECT * FROM artikel WHERE id=?", (item_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Artikel nicht gefunden.")
    errors = {}
    if not name.strip():
        errors["name"] = "Name ist Pflicht."
    if not sku.strip():
        errors["sku"] = "SKU ist Pflicht."
    if errors:
        with db_session() as conn:
            article = dict(conn.execute("SELECT * FROM artikel WHERE id=?", (item_id,)).fetchone())
        return templates.TemplateResponse("artikel_edit.html", {
            "request": request, "article": article, "errors": errors, "lang": request.session.get("lang", "de")
        })
    with db_session() as conn:
        conn.execute(
            "UPDATE artikel SET name=?, sku=?, menge=?, mindestbestand=?, lagerort=?, preis=?, notiz=? "
            "WHERE id=?",
            (name.strip(), sku.strip(), menge, mindestbestand, lagerort.strip(),
             round(preis, 2), notiz.strip(), item_id)
        )
    return RedirectResponse(f"/artikel/{item_id}", status_code=303)


# --- Detail -----------------------------------------------------------
@app.get("/artikel/{item_id}", response_class=HTMLResponse)
async def artikel_detail(request: Request, item_id: int):
    with db_session() as conn:
        row = conn.execute("SELECT * FROM artikel WHERE id=?", (item_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Artikel nicht gefunden.")
    return templates.TemplateResponse("artikel_detail.html", {
        "request": request, "lang": request.session.get("lang", "de"), "article": dict(row),
    })

# API: Artikel-Daten als JSON (für Edit-Modal)
@app.get("/api/artikel/{item_id}")
async def api_artikel(item_id: int):
    with db_session() as conn:
        row = conn.execute("SELECT * FROM artikel WHERE id=?", (item_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Artikel nicht gefunden.")
    return dict(row)


# --- Loeschen ---------------------------------------------------------
@app.get("/artikel/{item_id}/loeschen", response_class=HTMLResponse)
async def artikel_loeschen_form(request: Request, item_id: int):
    with db_session() as conn:
        article = conn.execute("SELECT * FROM artikel WHERE id=?", (item_id,)).fetchone()
    if not article:
        raise HTTPException(status_code=404, detail="Artikel nicht gefunden.")
    return templates.TemplateResponse("artikel_loeschen.html", {
        "request": request, "article": dict(article), "lang": request.session.get("lang", "de")
    })

@app.post("/artikel/{item_id}/loeschen")
async def artikel_loeschen_submit(request: Request, item_id: int):
    with db_session() as conn:
        conn.execute("DELETE FROM artikel WHERE id=?", (item_id,))
    return RedirectResponse("/artikel", status_code=303)


# --- QR-Code ----------------------------------------------------------
@app.get("/artikel/{item_id}/qr")
async def artikel_qr(item_id: int):
    with db_session() as conn:
        row = conn.execute("SELECT * FROM artikel WHERE id=?", (item_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Artikel nicht gefunden.")
    data = f"{os.environ.get('SITE_URL', 'http://localhost:8000')}/artikel/{row['id']}?sku={row['sku']}"
    qr = qrcode.QRCode(version=1, error_correction=qrcode.constants.ERROR_CORRECT_L, box_size=10, border=4)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return PlainTextResponse(buf.read(), media_type="image/png")


# --- Barcode ----------------------------------------------------------
@app.get("/artikel/{item_id}/barcode")
async def artikel_barcode(item_id: int):
    with db_session() as conn:
        row = conn.execute("SELECT * FROM artikel WHERE id=?", (item_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Artikel nicht gefunden.")
    sku = re.sub(r"\D", "", row["sku"])
    # EAN-13: genau 12 Ziffern → generiere 13-stellig
    if len(sku) == 12 and sku.isdigit():
        ean = barcode.get("ean13", sku, writer=ImageWriter())
    else:
        # Code128 als Fallback
        ean = barcode.get("code128", sku[:50] or "ITEM", writer=ImageWriter())
    buf = io.BytesIO()
    ean.write(buf, options={"write_text": False})
    buf.seek(0)
    return PlainTextResponse(buf.read(), media_type="image/png")


# --- Etiketten-Seite --------------------------------------------------
@app.get("/artikel/{item_id}/etikett", response_class=HTMLResponse)
async def artikel_etikett(request: Request, item_id: int):
    with db_session() as conn:
        row = conn.execute("SELECT * FROM artikel WHERE id=?", (item_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Artikel nicht gefunden.")
    return templates.TemplateResponse("etikett.html", {
        "request": request, "lang": request.session.get("lang", "de"), "article": dict(row),
    })


# --- Suche API --------------------------------------------------------
@app.get("/api/suche", response_class=JSONResponse)
async def api_suche(request: Request, q: str = Query(..., min_length=1)):
    query = f"%{q}%"
    with db_session() as conn:
        rows = conn.execute(
            "SELECT id, name, sku, menge FROM artikel WHERE name LIKE ? OR sku LIKE ? LIMIT 8",
            (query, query)
        ).fetchall()
    return [dict(r) for r in rows]


# --- Inventur ---------------------------------------------------------
# Vereinfacht: Masseinscan via Textarea, keine DB-Tabelle pro Scan.

@app.get("/inventur", response_class=HTMLResponse)
async def inventur_uebersicht(request: Request):
    """Inventur-Startseite."""
    has_session = request.session.get("inventur_active", False)
    skus_text = request.session.get("inventur_skus", "")
    sku_count = len(parse_skus(skus_text))
    return templates.TemplateResponse("inventur.html", {
        "request": request, "lang": request.session.get("lang", "de"),
        "has_running": has_session,
        "skus_text": skus_text,
        "sku_count": sku_count,
    })

@app.post("/inventur/start")
async def inventur_start(request: Request):
    """Inventur starten: Session setzen -> Scanner."""
    request.session["inventur_active"] = True
    request.session.pop("inventur_skus", None)
    return RedirectResponse("/inventur/scanner", status_code=303)

@app.get("/inventur/scanner", response_class=HTMLResponse)
async def inventur_scanner_get(request: Request):
    """Scanner: Textarea + Kamera."""
    if not request.session.get("inventur_active"):
        return RedirectResponse("/inventur", status_code=303)
    
    skus_text = request.session.get("inventur_skus", "")
    sku_count = len(parse_skus(skus_text))
    
    return templates.TemplateResponse("inventur_scanner.html", {
        "request": request, "lang": request.session.get("lang", "de"),
        "skus_text": skus_text,
        "sku_count": sku_count,
    })

@app.post("/inventur/scanner")
async def inventur_scanner_post(request: Request):
    """Scanner: POST wird ignoriert (alles passiert client-seitig)."""
    return RedirectResponse("/inventur/scanner", status_code=303)


@app.post("/inventur/auswerten", response_class=HTMLResponse)
async def inventur_auswerten(request: Request, skus_raw: str = Form("")):
    """Textarea-Wert parsen, SKUs zaehlen, Ergebnis vorbereiten."""
    if not request.session.get("inventur_active"):
        return RedirectResponse("/inventur", status_code=303)
    
    # SKUs speichern und zaehlen (alle Trennzeichen tolerant)
    lines = parse_skus(skus_raw)
    request.session["inventur_skus"] = skus_raw
    sku_counter = Counter(lines)
    total_scans = len(lines)
    
    # Ergebnisse: pro SKU den Artikel suchen
    results = []
    seen_skus = sorted(set(lines))
    
    with db_session() as conn:
        for sku in seen_skus:
            art = conn.execute(
                "SELECT id, name, sku, menge FROM artikel WHERE sku=?",
                (sku,)
            ).fetchone()
            
            alter_bestand = art["menge"] if art else 0
            
            results.append({
                "name": art["name"] if art else f"Unbekannt ({sku})",
                "sku": sku,
                "alter_bestand": alter_bestand,
                "neuer_bestand": sku_counter[sku],
                "differenz": sku_counter[sku] - alter_bestand,
            })
    
    # Sortiert nach Name
    results.sort(key=lambda x: x["name"])
    
    return templates.TemplateResponse("inventur_abschluss.html", {
        "request": request, "lang": request.session.get("lang", "de"),
        "results": results,
        "total_scans": total_scans,
    })

@app.post("/inventur/finalize")
async def inventur_finalize(request: Request):
    """Bestaende aktualisieren: UPDATE artikel SET menge=?, Session beenden."""
    if not request.session.get("inventur_active"):
        return RedirectResponse("/inventur", status_code=303)
    
    skus_text = request.session.get("inventur_skus", "")
    lines = parse_skus(skus_text)
    sku_counter = Counter(lines)
    
    with db_session() as conn:
        for sku, count in sku_counter.items():
            conn.execute(
                "UPDATE artikel SET menge=? WHERE sku=?",
                (count, sku)
            )
    
    request.session["inventur_active"] = False
    request.session["inventur_session"] = "abgeschlossen"
    request.session.pop("inventur_skus", None)
    
    return RedirectResponse("/inventur", status_code=303)

# --- Sprachumschaltung -------------------------------------------------
@app.get("/lang/{code}")
async def language_switch(request: Request, code: str):
    if code in ("de", "en"):
        request.session["lang"] = code
    ref = request.headers.get("Referer", "/")
    return RedirectResponse(ref, status_code=303)
