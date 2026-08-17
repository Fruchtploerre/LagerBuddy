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
    """Inventur starten: Neue Inventur-Zeile erstellen + Scanner öffnen."""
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
@app.get("/inventur/scanner", response_class=HTMLResponse)
async def inventur_scanner(request: Request,
                           action: str = Form(None),
                           artikel_id: int = Form(None),
                           amount: int = Form(None),
                           notiz: str = Form("")):
    """Barcode-Scanner: POST setzt/ändert Ist-Menge; GET zeigt Scanner-Seite."""
    if not request.session.get("inventur_active"):
        return RedirectResponse("/inventur", status_code=303)
    
    if action == "scan":
        # Neuer Scan: INSERT in inventur_scan
        if artikel_id is not None and notiz is not None:
            try:
                artikel_id = int(artikel_id)
                notiz_str = str(notiz) if notiz else ""
            except (ValueError, TypeError):
                pass
            else:
                inv_id = request.session.get("inventur_id")
                if inv_id:
                    with db_session() as conn:
                        conn.execute(
                            "INSERT INTO inventur_scan (inventur_id, artikel_id, notiz) VALUES (?, ?, ?)",
                            (inv_id, artikel_id, notiz_str)
                        )
        return RedirectResponse("/inventur/scanner", status_code=303)
    
    # Artikelliste holen
    with db_session() as conn:
        rows = conn.execute(
            "SELECT id, name, sku, menge FROM artikel ORDER BY name"
        ).fetchall()
    articles = [dict(r) for r in rows]
    
    # Gescannte Artikel zählen
    inv_id = request.session.get("inventur_id")
    scan_counts = []
    if inv_id:
        with db_session() as conn:
            srows = conn.execute(
                """SELECT artikel_id, COUNT(*) as anzahl, GROUP_CONCAT(notiz, ' | ') as notizen 
                   FROM inventur_scan WHERE inventur_id=? GROUP BY artikel_id""",
                (inv_id,)
            ).fetchall()
            for s in srows:
                d = dict(s)
                # Name suchen
                art_name = ""
                for a in articles:
                    if a["id"] == d["artikel_id"]:
                        art_name = a["name"]
                        break
                scan_counts.append({
                    "artikel_id": d["artikel_id"],
                    "name": art_name,
                    "sku": "",  # wird weiter unten eingesetzt
                    "anzahl": d["anzahl"],
                    "notizen": d["notizen"] or "",
                })
            # SKU ergänzen
            for sc in scan_counts:
                for a in articles:
                    if a["id"] == sc["artikel_id"]:
                        sc["sku"] = a["sku"]
                        break
    
    scanned_count = len(scan_counts)
    total_count = len(articles)
    
    return templates.TemplateResponse("inventur_scanner.html", {
        "request": request,
        "articles": articles,
        "scan_counts": scan_counts,
        "scanned_count": scanned_count,
        "total_count": total_count,
    })

@app.get("/inventur/abschluss", response_class=HTMLResponse)
async def inventur_abschluss(request: Request):
    """Differenz berechnen aus inventur_scan, Bestand aktualisieren."""
    if not request.session.get("inventur_active"):
        return RedirectResponse("/inventur", status_code=303)
    
    inv_id = request.session.get("inventur_id")
    
    results = []
    
    with db_session() as conn:
        # SELECT artikel_id, COUNT(*) as anzahl, GROUP_CONCAT(notiz, ' | ') as notizen
        # FROM inventur_scan WHERE inventur_id=? GROUP BY artikel_id
        srows = conn.execute(
            """SELECT i.id as inventur_id, i.status,
                      a.id as artikel_id, a.name, a.sku, a.menge as soll_menge,
                      COUNT(sc.id) as scan_anzahl,
                      GROUP_CONCAT(sc.notiz, ' | ') as notizen
               FROM inventur i
               LEFT JOIN inventur_scan sc ON sc.inventur_id = i.id
               JOIN artikel a ON a.id = sc.artikel_id
               WHERE i.id = ?
               GROUP BY sc.artikel_id""",
            (inv_id,)
        ).fetchall()
        
        # Alle Artikel durchgehen (auch welche ohne Scans)
        alle_rows = conn.execute(
            "SELECT id, name, sku, menge FROM artikel ORDER BY name"
        ).fetchall()
        
        # Map für schnelle Lookup
        scan_map = {}
        for r in srows:
            d = dict(r)
            aid = d["artikel_id"]
            scan_map[aid] = {
                "scan_anzahl": d["scan_anzahl"],
                "notizen": d["notizen"] or "",
            }
        
        positive = []
        negative = []
        
        for ar in alle_rows:
            ad = dict(ar)
            aid = ad["id"]
            soll = ad["menge"]
            info = scan_map.get(aid, {})
            ist = info.get("scan_anzahl", 0)
            notizen = info.get("notizen", "")
            diff = ist - soll
            
            results.append({
                "name": ad["name"],
                "sku": ad["sku"],
                "soll": soll,
                "ist": ist,
                "differenz": diff,
                "notizen": notizen,
            })
            
            if diff != 0:
                if diff > 0:
                    positive.append(results[-1])
                else:
                    negative.append(results[-1])
            
            # Artikel-Name laden
            row = conn.execute("SELECT name, sku FROM artikel WHERE id=?", (aid,)).fetchone()
        
        conn.commit()
    
    # Inventur-Session beenden
    with db_session() as conn:
        conn.execute("UPDATE inventur SET status='abgeschlossen' WHERE id=?", (inv_id,))
    request.session["inventur_active"] = False
    request.session.pop("inventur_id", None)
    
    return templates.TemplateResponse("inventur_abschluss.html", {
        "request": request,
        "results": results,
        "positive": positive,
        "negative": negative,
        "count_differences": len(positive) + len(negative),
        "datum": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    })
