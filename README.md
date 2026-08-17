# LagerBuddy 🏪

[🇬🇧 English version →](README.en.md)

Einfache Lagerverwaltung mit Barcode-Scanner, QR-Codes und Inventur.

---

## 📋 Features

- **Artikel-CRUD** mit Bestandsführung
- **QR-Code + Barcode** für jeden Artikel
- **Druckbares Etikett** mit QR, Barcode und Artikelinfos
- **Cmd+K-Suche** (Live-Suche über alle Artikel)
- **Inventur** mit Massenscan (Barcode-Scanner oder Copy-Paste)
- **DE/EN** Sprachumschaltung
- **Dark/Light Mode**

---

## 🚀 Schnellstart

```bash
# 1. Config erstellen
cp .env.example .env
# SECRET_KEY in .env setzen (wichtig für Session-Sicherheit!)

# 2. Starten
docker compose up -d --build

# 3. Öffnen
http://localhost:9100
```

---

## ⚙️ Umgebungsvariablen

| Variable | Pflicht | Default | Beschreibung |
|---|---|---|---|
| `SECRET_KEY` | ✅ | — | Session-Verschlüsselung (mit `secrets.token_hex(32)` generieren) |
| `SITE_URL` | — | `http://localhost:8000` | Öffentliche URL (für QR-Codes) |
| `DATA_DIR` | — | `/app/data` | Pfad zur SQLite-Datenbank |

---

## 🧱 Technik

| Komponente | Technologie |
|---|---|
| **Backend** | Python / FastAPI + SQLite |
| **Frontend** | Jinja2 + Tailwind CSS (CDN) + Tabler Icons |
| **QR/Barcode** | qrcode[pil] + python-barcode |
| **Deploy** | Docker / Docker Compose |

---

## 🔒 Lizenz

Privatnutzung kostenlos — kommerzielle Nutzung nur mit Lizenz.
Siehe [LICENSE.md](LICENSE.md)

---

## 📬 Kontakt

Peer Jacqui / 4MailDNS — kontakt@4maildns.email