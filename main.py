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
    """Übersicht: Alle Artikel anzeigen + Inventur starten."""
    with db_session() as conn:
        rows = conn.execute(
            "SELECT * FROM artikel ORDER BY name"
        ).fetchall()
    articles = [dict(r) for r in rows]
    has_running = request.session.get("inventur_active", False)
    return templates.TemplateResponse("inventur.html", {
        "request": request,
        "articles": articles,
        "has_running": has_running,
    })

@app.post("/inventur/start")
async def inventur_start(request: Request):
    """Inventur starten: Aktuelle Bestände als Soll merken + Scanner öffnen."""
    request.session["inventur_active"] = True
    request.session["inventur_soll"] = {}  # {artikel_id: soll_menge}
    request.session["inventur_ist"] = {}   # {artikel_id: ist_menge}
    with db_session() as conn:
        rows = conn.execute(
            "SELECT id, name, sku, menge FROM artikel ORDER BY name"
        ).fetchall()
    for r in rows:
        d = dict(r)
        request.session["inventur_soll"][str(d["id"])] = d["menge"]
    return RedirectResponse("/inventur/scanner", status_code=303)

@app.post("/inventur/scanner", response_class=HTMLResponse)
@app.get("/inventur/scanner", response_class=HTMLResponse)
async def inventur_scanner(request: Request,
                           action: str = Form(None),
                           artikel_id: int = Form(None),
                           amount: int = Form(None)):
    """Barcode-Scanner: POST setzt/ändert Ist-Menge; GET zeigt Scanner-Seite."""
    if not request.session.get("inventur_active"):
        return RedirectResponse("/inventur", status_code=303)
    
    # Artikel-ID wird als Text übergeben → umwandeln
    if artikel_id is not None:
        try:
            artikel_id = int(artikel_id)
        except (ValueError, TypeError):
            artikel_id = None
    
    if action == "set" or action == "adjust":
        ist = request.session.get("inventur_ist", {})
        if action == "set" and artikel_id:
            # Erstes Erfassen: Aktuelle Menge als Ist setzen
            with db_session() as conn:
                row = conn.execute("SELECT menge FROM artikel WHERE id=?", (artikel_id,)).fetchone()
            if row:
                ist[str(artikel_id)] = row["menge"]
        elif action == "adjust" and artikel_id and amount is not None:
            key = str(artikel_id)
            current = ist.get(key, 0)
            ist[key] = max(0, amount)
        request.session["inventur_ist"] = ist
    
    soll = request.session.get("inventur_soll", {})
    ist = request.session.get("inventur_ist", {})
    
    with db_session() as conn:
        rows = conn.execute(
            "SELECT id, name, sku, menge FROM artikel ORDER BY name"
        ).fetchall()
    articles = [dict(r) for r in rows]
    
    scanned_count = len(ist)
    total_count = len(articles)
    
    return templates.TemplateResponse("inventur_scanner.html", {
        "request": request,
        "articles": articles,
        "soll": soll,
        "ist": ist,
        "scanned_count": scanned_count,
        "total_count": total_count,
    })

@app.get("/inventur/abschluss", response_class=HTMLResponse)
async def inventur_abschluss(request: Request):
    """Differenz berechnen, speichern, Bestand aktualisieren."""
    if not request.session.get("inventur_active"):
        return RedirectResponse("/inventur", status_code=303)
    
    soll = request.session.get("inventur_soll", {})
    ist = request.session.get("inventur_ist", {})
    
    results = []
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    with db_session() as conn:
        for art_id_str, soll_menge in soll.items():
            art_id = int(art_id_str)
            ist_menge = ist.get(art_id_str, soll_menge)
            differenz = ist_menge - soll_menge
            
            # Inventur-Eintrag speichern
            conn.execute(
                "INSERT INTO inventur (datum, artikel_id, soll, ist, differenz) VALUES (?, ?, ?, ?, ?)",
                (now, art_id, soll_menge, ist_menge, differenz)
            )
            
            # Bestand auf Ist aktualisieren
            conn.execute(
                "UPDATE artikel SET menge = ? WHERE id = ?",
                (ist_menge, art_id)
            )
            
            # Artikel-Name laden
            row = conn.execute("SELECT name, sku FROM artikel WHERE id=?", (art_id,)).fetchone()
            results.append({
                "name": row["name"] if row else f"ID {art_id}",
                "sku": row["sku"] if row else "",
                "soll": soll_menge,
                "ist": ist_menge,
                "differenz": differenz,
            })
        
        conn.commit()
    
    # Inventur-Session beenden
    request.session["inventur_active"] = False
    request.session.pop("inventur_soll", None)
    request.session.pop("inventur_ist", None)
    
    positive = [r for r in results if r["differenz"] > 0]
    negative = [r for r in results if r["differenz"] < 0]
    
    return templates.TemplateResponse("inventur_abschluss.html", {
        "request": request,
        "results": results,
        "positive": positive,
        "negative": negative,
        "count_differences": len(positive) + len(negative),
        "datum": now,
    })
