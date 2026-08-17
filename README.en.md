# LagerBuddy 🏪

[🇩🇪 Deutsche Version →](README.md)

Simple inventory management with barcode scanner, QR codes and stocktaking.

---

## 📋 Features

- **Article CRUD** with stock management
- **QR-Code + Barcode** for every article
- **Printable label** with QR, barcode and article info
- **Cmd+K search** (live search across all articles)
- **Stocktaking** with batch scan (barcode scanner or copy-paste)
- **DE/EN** language switch
- **Dark/Light mode**

---

## 🚀 Quick Start

```bash
# 1. Create config
cp .env.example .env
# Set SECRET_KEY in .env (important for session security!)

# 2. Start
docker compose up -d --build

# 3. Open
http://localhost:9100
```

---

## ⚙️ Environment Variables

| Variable | Required | Default | Description |
|---|---|---|---|
| `SECRET_KEY` | ✅ | — | Session encryption (generate with `secrets.token_hex(32)`) |
| `SITE_URL` | — | `http://localhost:8000` | Public URL (for QR codes) |
| `DATA_DIR` | — | `/app/data` | Path to SQLite database |

---

## 🧱 Tech Stack

| Component | Technology |
|---|---|
| **Backend** | Python / FastAPI + SQLite |
| **Frontend** | Jinja2 + Tailwind CSS (CDN) + Tabler Icons |
| **QR/Barcode** | qrcode[pil] + python-barcode |
| **Deploy** | Docker / Docker Compose |

---

## 🔒 License

Free for private use — commercial use requires a license.
See [LICENSE.md](LICENSE.md)

---

## 📬 Contact

Peer Jacqui / 4MailDNS — kontakt@4maildns.email