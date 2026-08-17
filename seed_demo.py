#!/usr/bin/env python3
"""100 Demo-Artikel fuer LagerBuddy in die SQLite-DB schreiben."""
import sqlite3, random, os

DB = "/opt/lager-app/data/lager.db"

# Realistische Lager-Artikel (Schloss-Service + Buero)
basis = [
    ("Einsteckschloss Profilzylinder", "401012345678", 3.50),
    ("Schliesszylinder doppelt", "402643417224", 4.20),
    ("Tuerstopper Gummi", "400123456789", 1.80),
    ("Buerstenleiste 1m", "400987654321", 2.40),
    ("Notausgang-Schild", "401111222333", 5.90),
    ("Feuerschutz-Spray 500ml", "402222333444", 6.50),
    ("Fensterriegel", "403333444555", 3.10),
    ("Bandsicherung", "404444555666", 2.90),
    ("Scharnier 3D-verstellbar", "405555666777", 4.80),
    ("Tuerband Edelstahl", "406666777888", 5.20),
    ("Zylinderabdeckung", "407777888999", 1.50),
    ("Schluesselrohling Profil", "408888999000", 2.20),
    ("Panzerriegel-Adapter", "409999000111", 8.90),
    ("Riegelschloss", "410101010101", 12.50),
    ("Magnetkontakt Fenster", "411212121212", 3.80),
    ("Notfall-Hammer", "412323232323", 2.10),
    ("Brandschutztuer-Selbstschliesser", "413434343434", 18.90),
    ("Tuerpuffer", "414545454545", 1.20),
    ("Schliessblech", "415656565656", 1.90),
    ("Zugstange fuer Panzerriegel", "416767676767", 6.80),
    ("Seitenschliessung", "417878787878", 7.50),
    ("Fluchtstangenschloss", "418989898989", 24.90),
    ("Druckknopf", "419090909090", 1.40),
    ("Tuerkette", "420101010101", 2.60),
    ("Sperrbuegel", "421212121212", 3.40),
    ("Abschlussleiste", "422323232323", 4.10),
    ("Falzzusatzschloss", "423434343434", 9.80),
    ("Querriegelschloss", "424545454545", 11.90),
    ("Kastenriegel", "425656565656", 6.20),
    ("Vorhaengeschloss 40mm", "426767676767", 3.90),
    ("Vorhaengeschloss 60mm", "427878787878", 5.80),
    ("Kabelbinder 200mm", "428989898989", 0.15),
    ("Duelbel 8mm", "429090909090", 0.05),
    ("Schrauben 4x40", "430101010101", 0.08),
    ("Schrauben 5x60", "431212121212", 0.12),
    ("Bohrer HSS 6mm", "432323232323", 2.30),
    ("Bohrer HSS 8mm", "433434343434", 2.90),
    ("Akku-Schrauber Bit-Set", "434545454545", 7.90),
    ("Handschuhe Arbeitshandschuh", "435656565656", 1.70),
    ("Schutzbrille", "436767676767", 3.20),
    ("Stirnlampe LED", "437878787878", 4.50),
    ("Massband 3m", "438989898989", 2.10),
    ("Wasserwaage 40cm", "439090909090", 4.90),
    ("Zollstock 2m", "440101010101", 1.60),
    ("Cuttermesser", "441212121212", 1.30),
    ("Kugelschreiber Blau", "442323232323", 0.25),
    ("Kugelschreiber Schwarz", "443434343434", 0.25),
    ("Notizblock A5", "444545454545", 0.90),
    ("Aktenordner", "445656565656", 1.20),
    ("Hefter", "446767676767", 0.80),
    ("Locher", "447878787878", 2.40),
    ("Tacker", "448989898989", 3.10),
    ("Bueroklammern 100er", "449090909090", 0.35),
    ("Briefumschlag C5", "450101010101", 0.10),
    ("Briefumschlag C4", "451212121212", 0.18),
    ("Etiketten A4", "452323232323", 1.10),
    ("Druckerpapier A4 500er", "453434343434", 2.60),
    ("Tintenpatrone schwarz", "454545454545", 8.90),
    ("Tonerkartusche", "455656565656", 42.90),
    ("USB-Stick 32GB", "456767676767", 4.90),
    ("HDMI-Kabel 2m", "457878787878", 3.40),
    ("Netzwerkkabel 5m", "458989898989", 2.80),
    ("Maustaste", "459090909090", 0.30),
    ("Kaffeepads 10er", "460101010101", 1.90),
    ("Filterkaffee 500g", "461212121212", 3.90),
    ("Zucker 1kg", "462323232323", 0.80),
    ("Mineralwasser Kiste", "463434343434", 3.50),
    ("Klopapier 8er", "464545454545", 3.20),
    ("Handseife", "465656565656", 1.50),
    ("Spuelmittel", "466767676767", 1.10),
    ("Muellbeutel 60L", "467878787878", 1.80),
    ("Putzlappen", "468989898989", 0.60),
    ("Scheuerpad", "469090909090", 0.40),
    ("Staubsaugerbeutel", "470101010101", 2.90),
    ("Batterie AA 4er", "471212121212", 2.10),
    ("Batterie AAA 4er", "472323232323", 2.10),
    ("Batterie 9V", "473434343434", 2.60),
    ("LED-Lampe E27", "474545454545", 3.40),
    ("LED-Lampe GU10", "475656565656", 3.90),
    ("Sicherung 10A", "476767676767", 0.70),
    ("Klebeband", "477878787878", 0.95),
    ("Isolierband", "478989898989", 1.20),
    ("Schrumpfschlauch", "479090909090", 0.45),
    ("Kabelbinder klein", "480101010101", 0.08),
    ("Steckdosenleiste 5fach", "481212121212", 6.90),
    ("Verlaengerungskabel 10m", "482323232323", 7.80),
    ("Kuehlschrankmagnet", "483434343434", 0.50),
    ("Notizbuch A6", "484545454545", 0.75),
    ("Textmarker", "485656565656", 0.55),
    ("Korrekturroller", "486767676767", 0.90),
    ("Bleistift HB", "487878787878", 0.15),
    ("Radiergummi", "488989898989", 0.20),
    ("Lineal 30cm", "489090909090", 0.45),
    ("Schere 18cm", "490101010101", 1.90),
    ("Pritt-Stift", "491212121212", 0.85),
    ("Tapeziiermesser", "492323232323", 1.10),
    ("Fassadenbuerste", "493434343434", 3.30),
    ("Pinsel 40mm", "494545454545", 1.40),
    ("Pinsel 60mm", "495656565656", 1.90),
    ("Abdeckfolie 4x5m", "496767676767", 2.40),
]

orte = ["Regal A", "Regal B", "Regal C", "Schrank 1", "Schrank 2", "Werkstatt", "Buero", "Lager", "Keller"]

conn = sqlite3.connect(DB)
c = conn.cursor()
c.execute("SELECT COUNT(*) FROM artikel")
existing = c.fetchone()[0]
print(f"Bestehende Artikel: {existing}")

added = 0
for i in range(100):
    name, sku_base, preis = basis[i % len(basis)]
    if i >= len(basis):
        # Varianten mit Nummern-Suffix fuer die restlichen
        name = f"{name} #{i // len(basis) + 2}"
        sku = f"{sku_base}{i:02d}"[-13:]  # 13-stellig halten
    else:
        sku = f"{sku_base}{i:02d}"[-13:]
    menge = random.randint(0, 120)
    mindest = random.choice([0, 2, 5, 10, 20])
    ort = random.choice(orte)
    notiz = random.choice(["", "", "Achtung: nachbestellen", "Neu eingetroffen", "Sonderposten"])
    c.execute(
        "INSERT INTO artikel (name, sku, menge, mindestbestand, lagerort, preis, notiz) VALUES (?,?,?,?,?,?,?)",
        (name, sku, menge, mindest, ort, round(preis * random.uniform(0.9, 1.3), 2), notiz)
    )
    added += 1

conn.commit()
c.execute("SELECT COUNT(*) FROM artikel")
total = c.fetchone()[0]
conn.close()
print(f"{added} Artikel hinzugefuegt. Gesamt: {total}")
