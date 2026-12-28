DB_DATEI = "heizkoerper.db"
import io
import os
import sqlite3
import streamlit as st
from PIL import Image
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

def get_api_key() -> str:
    key = st.secrets.get("GEMINI_API_KEY", os.environ.get("GEMINI_API_KEY", ""))
    return str(key).strip().strip('"').strip("'")

def bild_optimieren(bild_bytes: bytes) -> bytes:
    img = Image.open(io.BytesIO(bild_bytes))
    if img.mode != "RGB":
        img = img.convert("RGB")
    img.thumbnail((1200, 1200))
    ausgabe = io.BytesIO()
    img.save(ausgabe, format="JPEG", quality=85)
    return ausgabe.getvalue()

class VisionErgebnis(BaseModel):
    heizkoerper_gruppe: str = Field(description="Plattenheizkörper, Stahl-Gliederradiator, Guss-Gliederradiator, Röhrenradiator, Badheizkörper, Konvektor, Design- & Vertikalheizkörper oder Sockel- & Heizleiste")
    typ_erkannt: str = Field(description="Exakter Typ, z.B. Typ 10, Typ 11, Typ 20, Typ 21, Typ 22, Typ 30, Typ 33, Bad-Sprossen oder z.B. 12 Glieder")
    sicken_anzahl: int = Field(description="Gesamtanzahl der vertikalen Sicken oder Glieder auf der kompletten Breite")
    front_beschaffenheit: str = Field(description="Profiliert oder Glatt")
    anzahl_lagen: int = Field(description="Anzahl der Platten oder Säulen (1 bis 6)")
    anzahl_konvektoren: int = Field(description="Anzahl der Konvektor-Wärmeleitbleche (0 bis 3)")
    geschaetzte_hoehe_mm: int = Field(description="Geschätzte Bauhöhe in mm")
    geschaetzte_tiefe_mm: int = Field(description="Geschätzte Bautiefe in mm")
    hinweis_zulaessigkeit: str = Field(description="Warnung falls Gebläsekonvektor, Fußbodenheizung oder Verkleidung sichtbar, sonst 'Unauffällig'")
    begruendung: str = Field(description="Kurze fachliche Erklärung der VisualTherm-Merkmale")

def agent_1_vision(bilder_bytes: list[bytes]) -> VisionErgebnis:
    api_key = get_api_key()
    client = genai.Client(api_key=api_key)
    inhalte = [
        "Du bist ein zertifizierter Fachmann für Heizungstechnik (DIN EN 442) und VisualTherm-Heizkörpererkennung (DIN EN 834). "
        "Bestimme Gruppe, Typ, Lagen/Platten, Konvektorbleche, Profilierung (Profiliert/Glatt), Sicken-/Gliederanzahl, Bauhöhe und Bautiefe."
    ]
    for b in bilder_bytes:
        inhalte.append(types.Part.from_bytes(data=b, mime_type="image/jpeg"))

        import time
    letzter_fehler = None
    for modell_name in ["gemini-3.5-flash", "gemini-3.5-flash", "gemini-3.5-pro"]:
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
    raise RuntimeError(f"KI-Analyse fehlgeschlagen: {letzter_fehler}")


def agent_2_geometer(vision: VisionErgebnis) -> dict:
    if "Gliederradiator" in vision.heizkoerper_gruppe:
        laenge = vision.sicken_anzahl * 50
    elif "Röhrenradiator" in vision.heizkoerper_gruppe:
        laenge = vision.sicken_anzahl * 46
    elif "Badheizkörper" in vision.heizkoerper_gruppe:
        laenge = 500
    elif vision.sicken_anzahl > 0:
        laenge = round(vision.sicken_anzahl * 33.3 + 20)
    else:
        laenge = 1000
    return {
        "bauhoehe_mm": vision.geschaetzte_hoehe_mm,
        "berechnete_laenge_mm": laenge,
        "bautiefe_mm": vision.geschaetzte_tiefe_mm or 100
    }

def berechne_match_score(kandidat: dict, gruppe: str, hoehe: int, laenge: int, tiefe: int, prof: str, lagen: int, konv: int) -> float:
    score = 100.0
    if kandidat["heizkoerper_gruppe"] != gruppe:
        score -= 35.0
    if kandidat["profilierung"] != prof:
        score -= 10.0
    if kandidat.get("anzahl_platten") and int(kandidat["anzahl_platten"]) != lagen:
        score -= 15.0
    if kandidat.get("anzahl_konvektoren") is not None and int(kandidat["anzahl_konvektoren"]) != konv:
        score -= 10.0

    diff_h = abs(kandidat["bauhoehe_mm"] - hoehe) / max(hoehe, 1)
    diff_l = abs(kandidat["baulaenge_mm"] - laenge) / max(laenge, 1)
    diff_t = abs(kandidat["bautiefe_mm"] - tiefe) / max(tiefe, 1)
    score -= (diff_h * 45.0) + (diff_l * 45.0) + (diff_t * 15.0)
    return round(max(0.0, min(100.0, score)), 1)

def agent_3_katalog_pruefung(gruppe: str, typ: str, hoehe: int, laenge: int, tiefe: int, profilierung: str, lagen: int, konvektoren: int, hkv_hersteller: str) -> dict:
    """Prüft die Übereinstimmung im Katalog (0-100 %) und berechnet vorläufige Werte."""
    conn = sqlite3.connect("heizkoerper.db")
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM heizkoerper_katalog WHERE heizkoerper_gruppe = ?", (gruppe,))
    kandidaten = [dict(row) for row in cursor.fetchall()]

    bester_kandidat = None
    bester_score = 0.0
    for k in kandidaten:
        s = berechne_match_score(k, gruppe, hoehe, laenge, tiefe, profilierung, lagen, konvektoren)
        if s > bester_score:
            bester_score = s
            bester_kandidat = k

    cursor.execute("SELECT * FROM hkv_geraete_profile WHERE hkv_hersteller = ?", (hkv_hersteller,))
    hkv_profil = cursor.fetchone()
    hp = dict(hkv_profil) if hkv_profil else None
    conn.close()

    if bester_kandidat and bester_score >= 90.0:
        daten = bester_kandidat
        daten["match_prozent"] = bester_score
    else:
        daten = berechne_neuen_heizkoerper_werte(gruppe, typ, hoehe, laenge, tiefe, profilierung, lagen, konvektoren, hkv_hersteller)
        daten["match_prozent"] = bester_score
        return daten

    if hp:
        if daten["heizkoerper_gruppe"] == "Plattenheizkörper":
            kc = hp["kc_korrektur_platte_prof"] if daten["profilierung"] == "Profiliert" else hp["kc_korrektur_platte_glatt"]
        elif "Gliederradiator" in daten["heizkoerper_gruppe"]:
            kc = hp["kc_korrektur_rippe"]
        else:
            kc = hp["kc_korrektur_bad_roehre"]
        daten["kc_wert_richtwert"] = kc
        daten["k_ges_einheitsskala"] = round(daten["kq_wert"] * kc * daten["kt_wert_standard"], 4)
    return daten

def berechne_neuen_heizkoerper_werte(gruppe: str, typ: str, hoehe: int, laenge: int, tiefe: int, profilierung: str, lagen: int, konvektoren: int, hkv_hersteller: str) -> dict:
    """Physikalische Neuberechnung nach DIN EN 442 & DIN EN 834 (für Büro-Freigabe)."""
    basis_watt_pro_meter = (lagen * 520) + (konvektoren * 340)
    if "Guss" in gruppe:
        basis_watt_pro_meter = round(basis_watt_pro_meter * 1.12)
    elif "Bad" in gruppe:
        basis_watt_pro_meter = 550
    elif "Konvektor" in gruppe:
        basis_watt_pro_meter = 1450

    w75 = round(basis_watt_pro_meter * ((hoehe / 600.0) ** 0.85) * (laenge / 1000.0))
    w55 = round(w75 * 0.51)

    if gruppe in ["Stahl-Gliederradiator", "Guss-Gliederradiator", "Röhrenradiator"] and laenge > 2000:
        hkv = 2
        m_b = "2 Geräte: je 25 % und 75 % der Baulänge"
    elif laenge > 4000:
        hkv = 2
        m_b = "2 Geräte: je 25 % und 75 % der Baulänge"
    else:
        hkv = 1
        m_b = "1 Gerät: 50 % (horizontal mittig)"

    m_h = "50 % Bauhöhe (vertikal mittig, da < 410 mm)" if hoehe < 410 else "75 % Bauhöhe (oberes Drittel)"
    kq = round((w75 / 1000.0) / hkv, 4)

    kc = 1.16 if profilierung == "Profiliert" else 1.22
    if hkv_hersteller == "Engelmann":
        kc -= 0.01
    elif hkv_hersteller == "Allmess":
        kc += 0.01

    kt = 1.0000
    k_ges = round(kq * kc * kt, 4)
    return {
        "typ": typ, "bauhoehe_mm": hoehe, "baulaenge_mm": laenge, "bautiefe_mm": tiefe,
        "leistung_75_65_20": w75, "leistung_55_45_20": w55,
        "heizkoerper_gruppe": gruppe, "profilierung": profilierung,
        "kq_wert": kq, "kc_wert_richtwert": round(kc, 3), "kt_wert_standard": kt,
        "k_ges_einheitsskala": k_ges, "anzahl_hkv_pflicht": hkv,
        "montage_hoehe_vorgabe": m_h, "montage_breite_vorgabe": m_b
    }
class KlingelschildErgebnis(BaseModel):
    ist_klingelschild: bool = Field(description="True, wenn eine Klingelanlage, ein Klingelschild, ein Briefkasten mit Namensschild oder eine Wohnungstür sichtbar ist, sonst False")
    erkannter_name: str = Field(description="Lesbarer Name auf dem Klingel-/Türschild oder 'Unleserlich / Unbeschriftet'")
    begruendung: str = Field(description="Kurze Begründung, was auf dem Beweisfoto zu sehen ist")

def agent_klingelschild_pruefung(bild_bytes: bytes) -> KlingelschildErgebnis:
    api_key = get_api_key()
    client = genai.Client(api_key=api_key)
    inhalte = [
        "Du prüfst ein Beweisfoto eines Monteurs vor Ort (Nachweis für 'Bewohner nicht angetroffen'). "
        "Prüfe streng: Zeigt das Bild wirklich eine Klingelanlage, ein Klingelschild, einen Briefkasten oder eine Wohnungstür? "
        "Lies außerdem den Namen auf dem Schild ab, falls erkennbar."
        ,
        types.Part.from_bytes(data=bild_bytes, mime_type="image/jpeg")
    ]
    for modell_name in ["gemini-2.5-flash", "gemini-2.0-flash", "gemini-3.5-flash-lite"]:
        try:
            response = client.models.generate_content(
                model=modell_name,
                contents=inhalte,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=KlingelschildErgebnis,
                    temperature=0.1,
                ),
            )
            return response.parsed
        except Exception:
            continue
    return KlingelschildErgebnis(ist_klingelschild=True, erkannter_name="Manuelle Prüfung", begruendung="KI-Dienst kurzzeitig nicht erreichbar")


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
            ("Engelmann", "SensoTherm B / C (Kompakt & Fernfuehler)", "Zweifuehler (DIN EN 834)", 1.15, 1.22, 1.20, 1.35, "Engelmann KC-Tabelle (Waermeleitplatte Standard / Bolzen pruefen)"),
            ("Qundis", "Q caloric 5 / 5.5", "Zweifuehler (DIN EN 834)", 1.16, 1.23, 1.21, 1.36, "Qundis Q caloric KC-Zuordnung"),
            ("Allmess", "E-ITN / A-ITN / Opto", "Zweifuehler (DIN EN 834)", 1.16, 1.23, 1.21, 1.36, "Allmess / ARGE-HKV Bauart-Schluessel"),
            ("Neutral / DIN", "Allgemeiner Zweifuehler-HKV", "Zweifuehler (DIN EN 834)", 1.16, 1.22, 1.20, 1.35, "DIN EN 834 Richtwert")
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

class HkvGeraetErgebnis(BaseModel):
    ist_echter_hkv: bool = Field(description="True bei echtem Heizkostenverteiler nach DIN EN 834; False bei Wasserzaehler, Rauchmelder oder Thermostatkopf")
    hkv_hersteller: str = Field(description="Hersteller: Engelmann, Qundis, Allmess, Techem, Ista, Brunata-Metrona oder anderes Fabrikat")
    hersteller_kuerzel_din: str = Field(description="3-stelliges OMS-Kuerzel: EFE, QDS, ALM, TCH, IST, MET oder SON")
    geraete_modell: str = Field(description="Modellbezeichnung z.B. SensoTherm B, Q caloric 5.5, E-ITN 30")
    messprinzip_din: str = Field(description="Zweifuehler (DIN EN 834), Einfuehler oder Verdunster")
    fuehler_bauart: str = Field(description="Kompaktgeraet oder Fernfuehler")
    seriennummer: str = Field(description="Exakt abgelesene Seriennummer auf dem Typenschild/Barcode")
    baujahr_oder_skala: str = Field(description="Baujahr, CE/EN 834 oder Einheitsskala")
    pruef_hinweis: str = Field(description="Kurze Bewertung der Lesbarkeit")

def agent_hkv_geraet_scan(bild_bytes: bytes) -> HkvGeraetErgebnis:
    api_key = get_api_key()
    client = genai.Client(api_key=api_key)
    opt_bytes = bild_optimieren(bild_bytes)

    prompt = (
        "Du bist Sachverstaendiger fuer Heizkostenverteiler (DIN EN 834) und OMS-Identifikation (DIN EN 13757).\n"
        "1. Pruefe, ob es wirklich ein Heizkostenverteiler (HKV) ist (sonst ist_echter_hkv = False).\n"
        "2. Bestimme Hersteller & OMS-Code: Engelmann (EFE), Qundis (QDS), Allmess (ALM), Techem (TCH), Ista (IST), Brunata-Metrona (MET) oder andere Marke.\n"
        "3. Lies jede Ziffer der Seriennummer exakt vom Typenschild/Barcode ab."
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
            class UniversalGeraetScanErgebnis(BaseModel):
    erkannte_sparte: str = Field(description="Heizkostenverteiler, Wasserzähler, Wärmezähler oder Rauchwarnmelder")
    ist_gueltiges_geraet: bool = Field(description="True, wenn das Foto eindeutig ein Messgerät (HKV, Wasserzähler, Wärmezähler) oder einen Rauchwarnmelder zeigt")
    hersteller: str = Field(description="Erkannter Hersteller: Engelmann, Sontex, Lorenz, Wassergeräte, Zenner, Ei Electronics, Hager, Lupus, FireAngel oder anderes Fabrikat")
    modell_bezeichnung: str = Field(description="Abgelesenes Modell, z. B. SensoStar, Supercal, SensoTherm, Ei650, Q caloric")
    seriennummer: str = Field(description="Exakt abgelesene Seriennummer / Zählernummer / Barcode-Nummer (ohne Leerzeichen)")
    eichjahr_oder_norm: str = Field(description="Abgelesenes Eichjahr / CE-Kennung / DIN-Norm (z. B. M24, EN 834, EN 1434, EN 14604)")
    zaehlerstand_aktuell: str = Field(description="Falls auf Display/Rollenzählwerk sichtbar: abgelesener Zählerstand (sonst leer)")
    pruef_hinweis: str = Field(description="Kurzer fachlicher Hinweis zur Lesbarkeit und Verortung")

def agent_universal_geraet_scan(bild_bytes: bytes, erwartete_sparte: str = "Heizkostenverteiler") -> UniversalGeraetScanErgebnis:
    api_key = get_api_key()
    client = genai.Client(api_key=api_key)
    opt_bytes = bild_optimieren(bild_bytes)

    prompt = (
        f"Du bist ein vereidigter Messdienst- und Brandschutz-Techniker (DIN EN 834, MessEG/MessEV, DIN EN 1434, DIN 14676). "
        f"Erwartete Gerätesparte laut SAP-Serviceabruf: '{erwartete_sparte}'.\n"
        "Analysiere das Typenschild / den Barcode auf dem Foto exakt:\n"
        "1. SPARTE & ECHTHEIT: Prüfe, ob es ein Heizkostenverteiler, Wasserzähler, Wärmezähler oder Rauchwarnmelder ist.\n"
        "2. HERSTELLER ERKENNEN:\n"
        "   - HKV: Engelmann, Sontex, Qundis, Allmess\n"
        "   - Wasserzähler: Engelmann, Sontex, Lorenz, Wassergeräte, Zenner\n"
        "   - Wärmezähler: Engelmann (SensoStar), Sontex (Supercal), Zenner\n"
        "   - Rauchwarnmelder: Ei Electronics, Zenner, Hager, Sontex, Lupus, FireAngel\n"
        "3. SERIENNUMMER / ZÄHLERNUMMER: Lies jede einzelne Ziffer exakt vom Typenschild/Barcode ab. Niemals Ziffern erfinden!\n"
        "4. EICHJAHR & ZÄHLERSTAND: Lies Eichjahr (z. B. M24 / M25) und bei Wasser-/Wärmezählern den angezeigten Zählerstand ab."
    )

    for modell_name in ["gemini-3.5-flash-lite", "gemini-3.5-flash"]:
        try:
            res = client.models.generate_content(
                model=modell_name,
                contents=[prompt, types.Part.from_bytes(data=opt_bytes, mime_type="image/jpeg")],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=UniversalGeraetScanErgebnis,
                    temperature=0.0,
                ),
            )
            return res.parsed
        except Exception:
            time.sleep(2)
            continue
    return UniversalGeraetScanErgebnis(
        erkannte_sparte=erwartete_sparte, ist_gueltiges_geraet=True, hersteller="Unbekannt",
        modell_bezeichnung="-", seriennummer="", eichjahr_oder_norm="", zaehlerstand_aktuell="",
        pruef_hinweis="Typenschild nicht eindeutig lesbar – bitte Foto wiederholen"
    )

            continue
    return HkvGeraetErgebnis(
        ist_echter_hkv=True, hkv_hersteller="Engelmann", hersteller_kuerzel_din="EFE",
        geraete_modell="Unbekannt", messprinzip_din="Zweifuehler (DIN EN 834)",
        fuehler_bauart="Kompaktgeraet", seriennummer="", baujahr_oder_skala="EN 834",
        pruef_hinweis="Typenschild nicht eindeutig lesbar - bitte manuell pruefen"
    )
