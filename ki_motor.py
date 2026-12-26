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
    heizkoerper_gruppe: str = Field(description="Plattenheizkörper, Gliederradiator, Badheizkörper oder Röhrenradiator")
    typ_erkannt: str = Field(description="Exakter Typ, z.B. Typ 10, Typ 11, Typ 20, Typ 21, Typ 22, Typ 33, Bad-Sprossen oder z.B. 12 Glieder")
    sicken_anzahl: int = Field(description="Gesamtanzahl der vertikalen Sicken oder Glieder auf der kompletten Breite")
    front_beschaffenheit: str = Field(description="Profiliert oder Glatt")
    geschaetzte_hoehe_mm: int = Field(description="Geschätzte Bauhöhe in mm (gängig: 300, 400, 500, 555, 600, 800, 900, 1200, 1500, 1800)")
    hkv_auf_bild_erkannt: str = Field(description="Engelmann, Qundis, Allmess, Sonstiger oder Keiner sichtbar")
    hinweis_zulaessigkeit: str = Field(description="Warnung falls Gebläsekonvektor, Fußbodenheizung oder Verkleidung sichtbar, sonst 'Unauffällig'")
    begruendung: str = Field(description="Kurze fachliche Erklärung der Erkennung")

def agent_1_vision(bilder_bytes: list[bytes]) -> VisionErgebnis:
    api_key = get_api_key()
    if not api_key:
        raise ValueError("Kein GEMINI_API_KEY in den Streamlit Secrets gefunden!")

    client = genai.Client(api_key=api_key)
    inhalte = [
        "Du bist ein zertifizierter Fachmann für Heizungstechnik (DIN EN 442) und Heizkostenabrechnung (DIN EN 834 / VisualTherm). "
        "Analysiere den Heizkörper auf diesen Bildern. Bestimme die Gruppe, den Typ (z.B. Typ 22), "
        "zähle alle vertikalen Sicken (ca. 33,3 mm Abstand) bzw. Glieder, schätze die Bauhöhe (555 mm Austauschmaß vs. 600 mm) "
        "und prüfe, ob ein Heizkostenverteiler (Engelmann, Qundis, Allmess) montiert ist."
    ]
    for b in bilder_bytes:
        inhalte.append(types.Part.from_bytes(data=b, mime_type="image/jpeg"))

    # Probiert nacheinander die stabilsten Modelle durch, falls eines gesperrt oder ausgelastet ist
    modelle = ["gemini-2.5-flash", "gemini-2.0-flash", "gemini-3.5-flash-lite", "gemini-1.5-flash"]
    letzter_fehler = None

    for modell_name in modelle:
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
            continue

    raise RuntimeError(f"Alle KI-Modelle meldeten einen Fehler. Letzte Meldung: {letzter_fehler}")

def agent_2_geometer(vision: VisionErgebnis) -> dict:
    if vision.heizkoerper_gruppe == "Gliederradiator":
        berechnete_laenge = vision.sicken_anzahl * 50
    elif vision.heizkoerper_gruppe == "Röhrenradiator":
        berechnete_laenge = vision.sicken_anzahl * 46
    elif vision.heizkoerper_gruppe == "Badheizkörper":
        berechnete_laenge = 500
    elif vision.sicken_anzahl > 0:
        berechnete_laenge = round(vision.sicken_anzahl * 33.3 + 20)
    else:
        berechnete_laenge = 1000
    return {"bauhoehe_mm": vision.geschaetzte_hoehe_mm, "berechnete_laenge_mm": berechnete_laenge}

def agent_3_datenbank(typ: str, hoehe: int, laenge: int, profilierung: str, hkv_hersteller: str, gruppe: str = "Plattenheizkörper"):
    conn = sqlite3.connect("heizkoerper.db")
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute("""
        SELECT * FROM heizkoerper_katalog 
        WHERE typ = ? AND profilierung = ?
        ORDER BY (ABS(bauhoehe_mm - ?) * 2 + ABS(baulaenge_mm - ?)) ASC
        LIMIT 1
    """, (typ, profilierung, hoehe, laenge))
    treffer = cursor.fetchone()

    if not treffer:
        cursor.execute("""
            SELECT * FROM heizkoerper_katalog 
            WHERE heizkoerper_gruppe LIKE ?
            ORDER BY (ABS(bauhoehe_mm - ?) * 2 + ABS(baulaenge_mm - ?)) ASC
            LIMIT 1
        """, (f"%{gruppe}%", hoehe, laenge))
        treffer = cursor.fetchone()

    cursor.execute("SELECT * FROM hkv_geraete_profile WHERE hkv_hersteller = ?", (hkv_hersteller,))
    hkv_profil = cursor.fetchone()
    conn.close()

    if not treffer:
        return None

    daten = dict(treffer)
    if hkv_profil:
        hp = dict(hkv_profil)
        if daten["heizkoerper_gruppe"] == "Plattenheizkörper":
            kc = hp["kc_korrektur_platte_prof"] if daten["profilierung"] == "Profiliert" else hp["kc_korrektur_platte_glatt"]
        elif daten["heizkoerper_gruppe"] == "Gliederradiator":
            kc = hp["kc_korrektur_rippe"]
        else:
            kc = hp["kc_korrektur_bad_roehre"]

        daten["kc_wert_richtwert"] = kc
        daten["k_ges_einheitsskala"] = round(daten["kq_wert"] * kc * daten["kt_wert_standard"], 4)
        daten["hkv_hinweis"] = hp["hinweis_zuordnung"]
    return daten
