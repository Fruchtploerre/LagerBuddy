# Lager-App

Eigenständige Lagerverwaltungs-App für Heim-/Bürobetriebe.

## Stack

- **Backend:** FastAPI + SQLite (SQL via sqlite3)
- **Frontend:** Jinja2 Templates + Tailwind CSS (CDN) + globale CSS-Komponenten
- **Deployment:** Docker Compose

## Features

- Dashboard mit Bestandsübersicht und Niederstands-Warnungen
- Vollständiges CRUD für Artikel (Name, SKU, Menge, Mindestbestand, Lagerort, Preis, Notiz)
- QR-Code pro Artikel (`/artikel/<id>/qr`)
- Barcode (EAN-13 oder Code128) pro Artikel (`/artikel/<id>/barcode`)
- Druckerfertiges Etikett mit QR + Barcode + Artikelinfos (`/artikel/<id>/etikett`)

## Schnellstart

```bash
cd /opt/lager-app
docker compose up -d --build
```

Dann im Browser öffnen: http://127.0.0.1:9100

## Tests (curl)

```bash
# Seiten prüfen
curl -o /dev/null -s -w "%{http_code}" http://127.0.0.1:9100/
curl -o /dev/null -s -w "%{http_code}" http://127.0.0.1:9100/artikel
curl -o /dev/null -s -w "%{http_code}" http://127.0.0.1:9100/artikel/neu

# Artikel anlegen
curl -X POST http://127.0.0.1:9100/artikel/neu \
  -d "name=SCH-M6&sku=SCH-M6-001&menge=50&mindestbestand=10&lagerort=Regal+A3&preis=0.15" \
  -L -o /dev/null -s -w "%{http_code}"

# QR-Code prüfen (file magic)
curl -f http://127.0.0.1:9100/artikel/1/qr | file -

# Barcode prüfen
curl -f http://127.0.0.1:9100/artikel/1/barcode | file -
```

## Konfiguration

| Variable      | Standard    | Beschreibung             |
|---------------|-------------|--------------------------|
| DATA_DIR      | /app/data   | Pfad zur SQLite-Datenbank |
| Port          | 127.0.0.1:9100 | Exposed Port         |

## Struktur

```
lagert-app/
├── main.py              # FastAPI-App + alle Routen
├── models.py            # SQLite-Init + db_session()
├── app/
│   ├── templates/       # Jinja2 HTML-Templates
│   └── static/          # Globale CSS (/static/global.css)
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .gitignore
└── README.md
```

## Sicherheit

- Ports nur an `127.0.0.1` gebunden → kein öffentlicher Zugriff
- Keine Secrets in Code oder DB
- Datenpersistenz über Docker Volume (`./data:/app/data`)

## Lizenz

Alle Rechte bei Peer Jacqui.
