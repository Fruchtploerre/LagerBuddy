"""Lager-App — FastAPI mit SQLite, Jinja2 und Tailwind."""
import io
import re
import qrcode
import barcode
from barcode.writer import ImageWriter
from fastapi import FastAPI, Form, Request, HTTPException
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse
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
