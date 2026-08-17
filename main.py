"""Lager-App — FastAPI mit SQLite, Jinja2 und Tailwind."""
import io
import re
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

from models import init_db, db_session

# App initialisieren
app = FastAPI(title="Lager-App")
app.add_middleware(SessionMiddleware, secret_key=secrets.token_hex(32))
app.mount("/static", StaticFiles(directory="/app/app/static"), name="static")
templates = Jinja2Templates(directory="/app/app/templates")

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
        "request": request,
        "articles": articles,
        "warnings": warnings,
        "total_menge": sum(a["menge"] for a in articles),
        "gesamt_wert": sum(a["menge"] * a["preis"] for a in articles),
    })


# --- Artikel-Liste ----------------------------------------------------
@app.get("/artikel", response_class=HTMLResponse)
async def artikel_liste(request: Request):
    with db_session() as conn:
        rows = conn.execute(
            "SELECT * FROM artikel ORDER BY name"
        ).fetchall()
    articles = [dict(r) for r in rows]
    return templates.TemplateResponse("artikel.html", {
        "request": request,
        "articles": articles,
    })


# --- Neu-Anlage -------------------------------------------------------
@app.get("/artikel/neu", response_class=HTMLResponse)
async def artikel_neu_form(request: Request):
    return templates.TemplateResponse("artikel_neu.html", {"request": request})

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
            "request": request, "name": name, "sku": sku,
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
    return templates.TemplateResponse("artikel_edit.html", {"request": request, "article": dict(row)})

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
            "request": request, "article": article, "errors": errors,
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
        "request": request, "article": dict(row),
    })


# --- Loeschen ---------------------------------------------------------
@app.get("/artikel/{item_id}/loeschen", response_class=HTMLResponse)
async def artikel_loeschen_form(request: Request, item_id: int):
    with db_session() as conn:
        article = conn.execute("SELECT * FROM artikel WHERE id=?", (item_id,)).fetchone()
    if not article:
        raise HTTPException(status_code=404, detail="Artikel nicht gefunden.")
    return templates.TemplateResponse("artikel_loeschen.html", {
        "request": request, "article": dict(article),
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
    data = f"https://lager-app.local/artikel/{row['id']}?sku={row['sku']}"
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
        "request": request, "article": dict(row),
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

@app.get("/inventur", response_class=HTMLResponse)
async def inventur_uebersicht(request: Request):
    """Übersicht: Inventur starten."""
    has_running = request.session.get("inventur_active", False)
    return templates.TemplateResponse("inventur.html", {
        "request": request,
        "has_running": has_running,
    })

@app.post("/inventur/start")
async def inventur_start(request: Request):
    """Inventur starten: Neue Inventur-Zeile erstellen + zum Scanner."""
    request.session["inventur_active"] = True
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with db_session() as conn:
        cur = conn.execute(
            "INSERT INTO inventur (datum, status) VALUES (?, 'aktiv')",
            (now,)
        )
        request.session["inventur_id"] = cur.lastrowid
    return RedirectResponse("/inventur/scanner", status_code=303)

@app.post("/inventur/scanner", response_class=HTMLResponse)
async def inventur_scanner_post(request: Request, wert: str = Form("")):
    """Barcode/Manuell erfassen: Wert in scan_log speichern."""
    if not request.session.get("inventur_active"):
        return RedirectResponse("/inventur", status_code=303)
    
    val = wert.strip()
    if val:
        inv_id = request.session.get("inventur_id")
        if inv_id:
            with db_session() as conn:
                conn.execute(
                    "INSERT INTO inventur_scan_log (inventur_id, wert) VALUES (?, ?)",
                    (inv_id, val)
                )
    return RedirectResponse("/inventur/scanner", status_code=303)

@app.get("/inventur/scanner", response_class=HTMLResponse)
async def inventur_scanner_get(request: Request):
    """Scanner-Seite: Kamera + manuelle Eingabe + gescannte Liste."""
    if not request.session.get("inventur_active"):
        return RedirectResponse("/inventur", status_code=303)
    
    inv_id = request.session.get("inventur_id")
    
    # Gescannte Werte zählen
    scan_counts = []
    if inv_id:
        with db_session() as conn:
            srows = conn.execute(
                "SELECT wert, COUNT(*) as anzahl FROM inventur_scan_log WHERE inventur_id=? GROUP BY wert ORDER BY wert",
                (inv_id,)
            ).fetchall()
            for s in srows:
                d = dict(s)
                # Artikel-Namen suchen
                art = conn.execute(
                    "SELECT name, sku, menge FROM artikel WHERE sku=? OR barcode=?",
                    (d["wert"], d["wert"])
                ).fetchone()
                d["name"] = art["name"] if art else ""
                d["sku"] = art["sku"] if art else ""
                d["alter_bestand"] = art["menge"] if art else 0
                scan_counts.append(d)
    
    total_scans = sum(s["anzahl"] for s in scan_counts)
    
    return templates.TemplateResponse("inventur_scanner.html", {
        "request": request,
        "scan_counts": scan_counts,
        "total_scans": total_scans,
    })

@app.get("/inventur/abschluss", response_class=HTMLResponse)
async def inventur_abschluss_view(request: Request):
    """Vorschau: Unterschiede anzeigen, aber noch NICHT aktualisieren."""
    if not request.session.get("inventur_active"):
        return RedirectResponse("/inventur", status_code=303)
    
    inv_id = request.session.get("inventur_id")
    results = []
    
    with db_session() as conn:
        # Alle Skus aus scan_log holen
        skus = conn.execute(
            "SELECT DISTINCT wert FROM inventur_scan_log WHERE inventur_id=?",
            (inv_id,)
        ).fetchall()
        
        for row in skus:
            wert = row["wert"]
            # Anzahl der Scans für diesen Wert
            anzahl_row = conn.execute(
                "SELECT COUNT(*) as cnt FROM inventur_scan_log WHERE inventur_id=? AND wert=?",
                (inv_id, wert)
            ).fetchone()
            scan_anzahl = anzahl_row["cnt"]
            
            # Artikel finden
            art = conn.execute(
                "SELECT id, name, sku, menge FROM artikel WHERE sku=? OR barcode=?",
                (wert, wert)
            ).fetchone()
            
            alter_bestand = art["menge"] if art else 0
            
            results.append({
                "name": art["name"] if art else "Unbekannt (" + wert + ")",
                "sku": wert,
                "alter_bestand": alter_bestand,
                "neuer_bestand": scan_anzahl,
                "differenz": scan_anzahl - alter_bestand,
            })
    
    # Sortiert nach Name
    results.sort(key=lambda x: x["name"])
    
    return templates.TemplateResponse("inventur_abschluss.html", {
        "request": request,
        "results": results,
        "datum": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "inv_id": inv_id,
    })

@app.post("/inventur/finalize", response_class=HTMLResponse)
async def inventur_finalize(request: Request):
    """Inventur abschließen: Bestände aktualisieren + Session beenden."""
    if not request.session.get("inventur_active"):
        return RedirectResponse("/inventur", status_code=303)
    
    inv_id = request.session.get("inventur_id")
    
    with db_session() as conn:
        # Für jede SKU im scan_log: SET menge = COUNT(*)
        entries = conn.execute(
            "SELECT wert, COUNT(*) as cnt FROM inventur_scan_log WHERE inventur_id=? GROUP BY wert",
            (inv_id,)
        ).fetchall()
        
        updated_count = 0
        for e in entries:
            wert = e["wert"]
            new_menge = e["cnt"]
            # Artikel aktualisieren (by sku oder barcode)
            conn.execute(
                "UPDATE artikel SET menge=? WHERE sku=? OR barcode=?",
                (new_menge, wert, wert)
            )
            updated_count += 1
        
        # scan_log aufräumen
        conn.execute("DELETE FROM inventur_scan_log WHERE inventur_id=?", (inv_id,))
        
        # alte inventur_scan auch aufräumen
        try:
            conn.execute("DELETE FROM inventur_scan WHERE inventur_id=?", (inv_id,))
        except:
            pass
    
    # Inventur als abgeschlossen markieren
    with db_session() as conn:
        conn.execute("UPDATE inventur SET status='abgeschlossen' WHERE id=?", (inv_id,))
    
    request.session["inventur_active"] = False
    request.session.pop("inventur_id", None)
    
    return RedirectResponse("/inventur/abschluss", status_code=303)
