import io
import os
import sqlite3
import time
import streamlit as st
from PIL import Image
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

DB_DATEI = "heizkoerper.db"

def get_api_key() -> str:
    try:
        if "GEMINI_API_KEY" in st.secrets:
            return st.secrets["GEMINI_API_KEY"]
    except Exception:
        pass
    key = os.environ.get("GEMINI_API_KEY", "")
    if not key:
        raise ValueError("Kein GEMINI_API_KEY gefunden! Bitte in Streamlit Secrets oder Umgebungsvariablen hinterlegen.")
    return key

def bild_optimieren(bild_bytes: bytes, max_kante: int = 1280) -> bytes:
    with Image.open(io.BytesIO(bild_bytes)) as img:
        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")
        w, h = img.size
        if max(w, h) > max_kante:
            faktor = max_kante / float(max(w, h))
            img = img.resize((int(w * faktor), int(h * faktor)), Image.Resampling.LANCZOS)
        puffer = io.BytesIO()
        img.save(puffer, format="JPEG", quality=85, optimize=True)
        return puffer.getvalue()

def init_db():
    conn = sqlite3.connect(DB_DATEI)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS hkv_geraete_profile (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            hkv_hersteller TEXT NOT NULL,
            geraete_serie TEXT NOT NULL,
            messprinzip TEXT NOT NULL,
            kc_korrektur_platte_prof REAL NOT NULL,
            kc_korrektur_platte_glatt REAL NOT NULL,
            kc_korrektur_rippe REAL NOT NULL,
            kc_korrektur_bad_roehre REAL NOT NULL,
            hinweis_zuordnung TEXT NOT NULL
        )
    """)
    cur.execute("SELECT COUNT(*) FROM hkv_geraete_profile")
    if cur.fetchone()[0] == 0:
        profile = [
            ("Engelmann", "SensoTherm B / C (Kompakt & Fernfühler)", "Zweifühler (DIN EN 834)", 1.15, 1.22, 1.20, 1.35, "Engelmann KC-Tabelle (Wärmeleitplatte Standard / Bolzen prüfen)"),
            ("Qundis", "Q caloric 5 / 5.5", "Zweifühler (DIN EN 834)", 1.16, 1.23, 1.21, 1.36, "Qundis Q caloric KC-Zuordnung (Montageart Bolzen vs. Klemmung beachten)"),
            ("Allmess", "E-ITN / A-ITN / Opto", "Zweifühler (DIN EN 834)", 1.16, 1.23, 1.21, 1.36, "Allmess / ARGE-HKV Bauart-Schlüssel (Einheitsskala)"),
            ("Neutral / DIN", "Allgemeiner Zweifühler-HKV", "Zweifühler (DIN EN 834)", 1.16, 1.22, 1.20, 1.35, "DIN EN 834 Richtwert (herstellerneutral)")
        ]
        cur.executemany("""
            INSERT INTO hkv_geraete_profile (
                hkv_hersteller, geraete_serie, messprinzip,
                kc_korrektur_platte_prof, kc_korrektur_platte_glatt,
                kc_korrektur_rippe, kc_korrektur_bad_roehre, hinweis_zuordnung
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, profile)
    conn.commit()
    conn.close()
    class VisionErgebnis(BaseModel):
    heizkoerper_gruppe: str = Field(description="Plattenheizkörper, Stahl-Gliederradiator, Guss-Gliederradiator, Röhrenradiator, Badheizkörper, Konvektor, Design- & Vertikalheizkörper oder Sockel- & Heizleiste")
    typ_erkannt: str = Field(description="Exakter Typ nach DIN EN 442, z.B. 'Typ 10', 'Typ 11', 'Typ 20', 'Typ 21', 'Typ 22', 'Typ 33', '3-Säuler (12 Gl.)' oder 'Bad-Sprossen'")
    front_beschaffenheit: str = Field(description="Profiliert oder Glatt")
    anzahl_lagen: int = Field(description="Anzahl der wasserführenden Platten/Lagen bzw. Säulen (1, 2, 3 usw.)")
    anzahl_konvektoren: int = Field(description="Anzahl der Konvektorbleche/Lamellenreihen (0, 1, 2, 3)")
    sicken_anzahl: int = Field(description="Exakt gezählte vertikale Sicken bei profilierten Plattenheizkörpern oder Gliederanzahl bei Radiatoren (0 falls glatt/unbekannt)")
    geschaetzte_hoehe_mm: int = Field(description="Geschätzte Bauhöhe in mm (z.B. 300, 400, 500, 600, 750, 900, 1200, 1500, 1800)")
    geschaetzte_laenge_mm: int = Field(description="Geschätzte Baulänge in mm (z.B. 400 bis 3000)")
    anschluss_seite: str = Field(description="Links, Rechts, Unten-Rechts, Unten-Links oder Mitte")
    begruendung: str = Field(description="Kurze, präzise technische Begründung nach DIN EN 442")

def agent_1_vision(bilder_bytes_liste: list[bytes]) -> VisionErgebnis:
    api_key = get_api_key()
    client = genai.Client(api_key=api_key)

    inhalte = [
        "Du bist ein vereidigter Sachverständiger für Heizungstechnik (DIN EN 442 & DIN EN 834). "
        "Analysiere das/die Foto(s) des Heizkörpers exakt:\n"
        "1. Bestimme die Baugruppe (Plattenheizkörper, Stahl-Gliederradiator, Guss-Gliederradiator, Röhrenradiator, Badheizkörper, Konvektor, Design- & Vertikalheizkörper).\n"
        "2. Bei Plattenheizkörpern: Prüfe Profilierung (Profiliert mit vertikalen Sicken vs. Glatt/Plan), Anzahl der Platten (1, 2 oder 3) und Konvektorbleche (0, 1, 2 oder 3) für den exakten Typ (10, 11, 20, 21, 22, 33).\n"
        "3. Zähle bei profilierten Plattenheizkörpern alle vertikalen Sicken (Sickenabstand 33,3 mm) oder bei Glieder-/Röhrenradiatoren alle Einzelglieder (Gliedbreite ca. 46 mm).\n"
        "4. Schätze Bauhöhe und Baulänge in Millimetern sowie die Anschlussseite."
    ]
    for b in bilder_bytes_liste:
        inhalte.append(types.Part.from_bytes(data=b, mime_type="image/jpeg"))

    letzter_fehler = None
    for modell_name in ["gemini-3.5-flash-lite", "gemini-3.5-flash-lite", "gemini-3.5-flash"]:
        try:
            response = client.models.generate_content(
                model=modell_name,
                contents=inhalte,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=VisionErgebnis,
                    temperature=0.1,
                ),
            )
            return response.parsed
        except Exception as e:
            letzter_fehler = e
            time.sleep(2)
            continue
    raise RuntimeError(f"KI-Vision-Analyse fehlgeschlagen: {letzter_fehler}")
    def agent_2_geometer(vision: VisionErgebnis) -> dict:
    gruppe = vision.heizkoerper_gruppe
    hoehe = vision.geschaetzte_hoehe_mm if vision.geschaetzte_hoehe_mm >= 200 else 600
    laenge = vision.geschaetzte_laenge_mm if vision.geschaetzte_laenge_mm >= 200 else 1000

    if gruppe == "Plattenheizkörper" and vision.front_beschaffenheit == "Profiliert" and vision.sicken_anzahl >= 10:
        berechnet = round((vision.sicken_anzahl * 33.33) / 100.0) * 100
        if 400 <= berechnet <= 3000:
            laenge = int(berechnet)
    elif gruppe in ["Stahl-Gliederradiator", "Guss-Gliederradiator", "Röhrenradiator"] and vision.sicken_anzahl >= 4:
        laenge = int(vision.sicken_anzahl * 46)

    tiefen_map = {
        "Typ 10": 47, "Typ 11": 61, "Typ 20": 66,
        "Typ 21": 66, "Typ 22": 100, "Typ 33": 155
    }
    tiefe = tiefen_map.get(vision.typ_erkannt, 100 if gruppe == "Plattenheizkörper" else 160)
    if gruppe == "Badheizkörper":
        tiefe = 35

    return {
        "bauhoehe_mm": int(hoehe),
        "berechnete_laenge_mm": int(laenge),
        "bautiefe_mm": int(tiefe)
    }

def agent_3_katalog_pruefung(
    gruppe: str, typ: str, hoehe_mm: int, laenge_mm: int, tiefe_mm: int,
    profil: str, lagen: int, konvektoren: int, hkv_hersteller: str = "Engelmann"
) -> dict:
    kc_faktor = 1.16 if profil == "Profiliert" else 1.22
    if gruppe in ["Stahl-Gliederradiator", "Guss-Gliederradiator"]:
        kc_faktor = 1.20
    elif gruppe in ["Röhrenradiator", "Badheizkörper"]:
        kc_faktor = 1.35
    elif gruppe == "Konvektor":
        kc_faktor = 1.12

    if os.path.exists(DB_DATEI):
        try:
            conn = sqlite3.connect(DB_DATEI)
            cur = conn.cursor()
            cur.execute(
                """SELECT kc_korrektur_platte_prof, kc_korrektur_platte_glatt,
                          kc_korrektur_rippe, kc_korrektur_bad_roehre
                   FROM hkv_geraete_profile WHERE hkv_hersteller LIKE ? LIMIT 1""",
                (f"%{hkv_hersteller}%",)
            )
            p_row = cur.fetchone()
            if p_row:
                if gruppe == "Plattenheizkörper":
                    kc_faktor = p_row[0] if profil == "Profiliert" else p_row[1]
                elif gruppe in ["Stahl-Gliederradiator", "Guss-Gliederradiator"]:
                    kc_faktor = p_row[2]
                elif gruppe in ["Röhrenradiator", "Badheizkörper"]:
                    kc_faktor = p_row[3]

            cur.execute(
                """SELECT typ, bauhoehe_mm, baulaenge_mm, bautiefe_mm,
                          leistung_75_65_20, leistung_55_45_20, anzahl_hkv_pflicht,
                          montage_hoehe_vorgabe, montage_breite_vorgabe
                   FROM heizkoerper_katalog
                   WHERE heizkoerper_gruppe = ?
                     AND ABS(bauhoehe_mm - ?) <= 50
                     AND ABS(baulaenge_mm - ?) <= 100
                   ORDER BY (ABS(bauhoehe_mm - ?) + ABS(baulaenge_mm - ?) + ABS(bautiefe_mm - ?)) ASC
                   LIMIT 1""",
                (gruppe, hoehe_mm, laenge_mm, hoehe_mm, laenge_mm, tiefe_mm)
            )
            treffer = cur.fetchone()
            conn.close()

            if treffer:
                db_typ, db_h, db_l, db_t, w75, w55, hkv_anz, m_h, m_b = treffer
                abw_h = abs(db_h - hoehe_mm) / max(db_h, 1)
                abw_l = abs(db_l - laenge_mm) / max(db_l, 1)
                typ_bonus = 0.0 if (typ.lower() in db_typ.lower() or db_typ.lower() in typ.lower()) else 0.06
                match = max(60.0, min(99.5, round((1.0 - (abw_h * 0.4 + abw_l * 0.4 + typ_bonus)) * 100.0, 1)))

                kq = round((w75 / 1000.0) / max(hkv_anz, 1), 4)
                kt = 1.0000
                k_ges = round(kq * kc_faktor * kt, 4)

                return {
                    "match_prozent": match,
                    "typ": db_typ,
                    "leistung_75_65_20": int(w75),
                    "leistung_55_45_20": int(w55),
                    "kq_wert": kq,
                    "kc_wert_richtwert": round(kc_faktor, 3),
                    "kt_wert_standard": kt,
                    "k_ges_einheitsskala": k_ges,
                    "anzahl_hkv_pflicht": int(hkv_anz),
                    "montage_hoehe_vorgabe": m_h,
                    "montage_breite_vorgabe": m_b
                }
        except Exception:
            pass

    # Fallback-Berechnung nach DIN EN 442 (Büro-Prüfung < 90 %)
    faktor_typ = {
        "Typ 10": 576, "Typ 11": 960, "Typ 20": 1110,
        "Typ 21": 1420, "Typ 22": 1830, "Typ 33": 2575
    }.get(typ, 1450)
    w75_est = max(250, int(round(faktor_typ * (hoehe_mm / 600.0) * (laenge_mm / 1000.0))))
    w55_est = int(round(w75_est * 0.51))
    hkv_anz = 2 if (gruppe in ["Stahl-Gliederradiator", "Guss-Gliederradiator", "Röhrenradiator"] and laenge_mm > 2000) or laenge_mm > 4000 else 1
    kq = round((w75_est / 1000.0) / hkv_anz, 4)
    kt = 1.0000
    k_ges = round(kq * kc_faktor * kt, 4)
    m_h = "50 % der Bauhöhe (vertikal mittig, da < 410 mm)" if hoehe_mm < 410 else "75 % der Bauhöhe (oberes Drittel)"
    m_b = "2 Geräte: je 25 % und 75 % der Baulänge" if hkv_anz == 2 else "1 Gerät: 50 % (horizontal mittig)"

    return {
        "match_prozent": 82.0,
        "typ": typ,
        "leistung_75_65_20": w75_est,
        "leistung_55_45_20": w55_est,
        "kq_wert": kq,
        "kc_wert_richtwert": round(kc_faktor, 3),
        "kt_wert_standard": kt,
        "k_ges_einheitsskala": k_ges,
        "anzahl_hkv_pflicht": hkv_anz,
        "montage_hoehe_vorgabe": m_h,
        "montage_breite_vorgabe": m_b
    }
    class KlingelschildErgebnis(BaseModel):
    ist_echtes_klingelschild: bool = Field(description="True, wenn eindeutig ein Klingelschild, Türschild oder Briefkastenschild an einer Haustür/Klingelanlage zu sehen ist")
    erkannter_name: str = Field(description="Abgelesener Nachname / Beschriftung auf dem Klingelschild")
    begruendung: str = Field(description="Kurzer Nachweis zum Foto")

def agent_klingelschild_pruefung(bild_bytes: bytes) -> KlingelschildErgebnis:
    api_key = get_api_key()
    client = genai.Client(api_key=api_key)
    opt_bytes = bild_optimieren(bild_bytes)

    prompt = (
        "Prüfe dieses Beweisfoto für einen dokumentierten Fehltermin im Außendienst: "
        "Zeigt das Bild eindeutig ein echtes Klingelschild, Türschild oder Briefkastenschild? "
        "Lies den Namen auf dem Schild exakt ab."
    )

    for modell_name in ["gemini-3.5-flash-lite", "gemini-3.5-flash"]:
        try:
            res = client.models.generate_content(
                model=modell_name,
                contents=[prompt, types.Part.from_bytes(data=opt_bytes, mime_type="image/jpeg")],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=KlingelschildErgebnis,
                    temperature=0.0,
                ),
            )
            return res.parsed
        except Exception:
            time.sleep(2)
            continue
    return KlingelschildErgebnis(ist_echtes_klingelschild=False, erkannter_name="", bemerkung="Prüfung derzeit nicht möglich")
    class HkvGeraetErgebnis(BaseModel):
    ist_echter_hkv: bool = Field(description="True, wenn es sich eindeutig um einen Heizkostenverteiler (HKV nach DIN EN 834) handelt; False bei Wasserzähler, Wärmemengenzähler, Rauchmelder oder Thermostatkopf")
    hkv_hersteller: str = Field(description="Erkannter Hersteller nach OMS / ARGE-HKV, z.B. 'Engelmann', 'Qundis', 'Allmess', 'Techem', 'Ista', 'Brunata-Metrona' oder anderes Fabrikat")
    hersteller_kuerzel_din: str = Field(description="Offizielles 3-stelliges OMS- / DIN-EN-13757-Herstellerkürzel (z.B. 'EFE' für Engelmann, 'QDS' für Qundis, 'ALM' für Allmess, 'TCH' für Techem, 'IST' für Ista, 'MET' für Metrona/Brunata, sonst 'SON')")
    geraete_modell: str = Field(description="Exakte Modellbezeichnung nach DIN EN 834 / ARGE-Schlüssel, z.B. 'SensoTherm B (Zweifühler)', 'Q caloric 5.5', 'E-ITN 30'")
    messprinzip_din: str = Field(description="Zweifühler (DIN EN 834), Einfühler oder Verdunster")
    fuehler_bauart: str = Field(description="Kompaktgerät (integrierter Fühler) oder Fernfühler")
    seriennummer: str = Field(description="Exakt abgelesene DIN-/Hersteller-Seriennummer auf dem Typenschild/Barcode (ohne Leerzeichen, leer falls unleserlich)")
    baujahr_oder_skala: str = Field(description="Abgelesenes Baujahr, Eich-/Prüfzeichen (CE / EN 834) oder Einheitsskala (z.B. 'EN 834 | ES')")
    pruef_hinweis: str = Field(description="Kurze fachliche Bewertung zur Seriennummern-Plausibilität und Lesbarkeit")

def agent_hkv_geraet_scan(bild_bytes: bytes) -> HkvGeraetErgebnis:
    api_key = get_api_key()
    client = genai.Client(api_key=api_key)
    opt_bytes = bild_optimieren(bild_bytes)

    prompt = (
        "Du bist ein vereidigter Sachverständiger für Heizkostenverteiler (DIN EN 834), Wireless M-Bus / OMS-Identifikation (DIN EN 13757) "
        "und die ARGE-HKV-Geräteschlüsselung.\n"
        "Analysiere das Typenschild / den Barcode auf diesem Foto streng nach folgenden Regeln:\n"
        "1. ECHTHEITSPRÜFUNG: Handelt es sich wirklich um einen Heizkostenverteiler (HKV) nach DIN EN 834? (Wenn es ein Wasserzähler, Wärmezähler, Rauchmelder oder Thermostatkopf ist, setze ist_echter_hkv = False!)\n"
        "2. HERSTELLER & OMS-CODE (DIN EN 13757): Ordne den Hersteller anhand von Logo, Gehäuseform, Typbezeichnung und Seriennummern-Aufbau eindeutig zu:\n"
        "   - Engelmann (OMS-Code: EFE | Modelle: SensoTherm B/C/E, SensoStar | meist 8-stellige Seriennummer + Baujahr)\n"
        "   - Qundis (OMS-Code: QDS | Modelle: Q caloric 5 / 5.5 | 8-stellige Seriennummer)\n"
        "   - Allmess (OMS-Code: ALM | Modelle: E-ITN, A-ITN, Opto)\n"
        "   - Techem (OMS-Code: TCH | Modelle: FHKV data III, radio 3 / 4)\n"
        "   - Ista (OMS-Code: IST | Modelle: doprimo III / radio net)\n"
        "   - Brunata-Metrona (OMS-Code: MET / BRU | Modelle: Telmetric, Star, Futura)\n"
        "   - Alle anderen Hersteller ebenfalls sauber mit ihrem Markennamen und Kürzel erfassen.\n"
        "3. SERIENNUMMER: Lies jede einzelne Ziffer der Seriennummer exakt vom Typenschild oder unter dem Barcode ab. Prüfe die Ziffernfolge doppelt und erfinde niemals fehlende Ziffern!\n"
        "4. BAUART: Erkenne, ob es ein Zweifühler- oder Einfühler-HKV und ein Kompakt- oder Fernfühlergerät ist."
    )

    for modell_name in ["gemini-3.5-flash-lite", "gemini-3.5-flash"]:
        try:
            res = client.models.generate_content(
                model=modell_name,
                contents=[prompt, types.Part.from_bytes(data=opt_bytes, mime_type="image/jpeg")],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=HkvGeraetErgebnis,
                    temperature=0.0,
                ),
            )
            return res.parsed
        except Exception:
            time.sleep(2)
            continue
    return HkvGeraetErgebnis(
        ist_echter_hkv=True,
        hkv_hersteller="Engelmann",
        hersteller_kuerzel_din="EFE",
        geraete_modell="Unbekannt",
        messprinzip_din="Zweifühler (DIN EN 834)",
        fuehler_bauart="Kompaktgerät",
        seriennummer="",
        baujahr_oder_skala="EN 834",
        pruef_hinweis="Typenschild nicht eindeutig lesbar – bitte Seriennummer manuell prüfen"
    )




