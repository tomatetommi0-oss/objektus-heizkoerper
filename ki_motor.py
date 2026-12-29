import io, os, re, sqlite3, time
from PIL import Image
from pydantic import BaseModel, Field
from google import genai
from google.genai import types

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "heizkoerper.db")
GEMINI_MODELLE_VIS = ["gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-2.5-flash"]
GEMINI_MODELLE_OCR = ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-2.5-flash"]

def get_api_key() -> str:
    try:
        import streamlit as st
        if "GEMINI_API_KEY" in st.secrets:
            return str(st.secrets["GEMINI_API_KEY"]).strip()
    except Exception:
        pass
    env_path = os.path.join(BASE_DIR, ".env")
    if os.path.exists(env_path):
        for line in open(env_path, encoding="utf-8"):
            if line.startswith("GEMINI_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"')
    return os.environ.get("GEMINI_API_KEY", "").strip()
def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("CREATE TABLE IF NOT EXISTS heizkoerper_katalog (id INTEGER PRIMARY KEY AUTOINCREMENT, hersteller TEXT, typ TEXT, bauhoehe_mm INTEGER, baulaenge_mm INTEGER, bautiefe_mm INTEGER, leistung_75_65_20 REAL, leistung_55_45_20 REAL, kq_wert REAL, kc_richtwert REAL)")
    conn.commit()
    conn.close()

def bild_optimieren(bild_bytes: bytes, max_kb: int = 280) -> bytes:
    with Image.open(io.BytesIO(bild_bytes)) as img:
        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")
        w, h = img.size
        if max(w, h) > 1024:
            f = 1024.0 / float(max(w, h))
            img = img.resize((int(w * f), int(h * f)), Image.Resampling.LANCZOS)
        daten = bild_bytes
        for qual in (85, 70, 55, 40):
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=qual, optimize=True)
            daten = buf.getvalue()
            if len(daten) <= max_kb * 1024:
                return daten
        return daten
class HeizkoerperVisionErgebnis(BaseModel):
    ist_gueltiger_heizkoerper: bool = Field(description="True wenn Heizkörper erkennbar")
    heizkoerper_gruppe: str = Field(description="VisualTherm-Gruppe")
    typ_erkannt: str = Field(description="Typ 10, 11, 20, 21, 22, 33, Gliederradiator, Badheizkörper, Konvektor")
    front_beschaffenheit: str = Field(description="Profiliert oder Glatt")
    anzahl_lagen: int = Field(description="1, 2 oder 3")
    anzahl_konvektoren: int = Field(description="0, 1, 2 oder 3")
    geschaetzte_hoehe_mm: int = Field(description="Bauhöhe mm")
    geschaetzte_laenge_mm: int = Field(description="Baulänge mm")
    sicken_anzahl: int = Field(description="Sickenanzahl")
    erkennungs_begruendung: str = Field(description="Begründung")

def agent_1_vision(bilder_bytes: list[bytes], monteur_mass_hinweis: str = "") -> HeizkoerperVisionErgebnis:
    client = genai.Client(api_key=get_api_key())
    prompt = "Analysiere diesen Heizkörper nach VisualTherm / DIN EN 442 ohne zu raten. " + (f"Messwerte Monteur: {monteur_mass_hinweis}" if monteur_mass_hinweis else "")
    contents = [prompt] + [types.Part.from_bytes(data=bild_optimieren(b), mime_type="image/jpeg") for b in bilder_bytes]
    for modell in GEMINI_MODELLE_VIS:
        try:
            res = client.models.generate_content(model=modell, contents=contents, config=types.GenerateContentConfig(response_mime_type="application/json", response_schema=HeizkoerperVisionErgebnis, temperature=0.0))
            return res.parsed
        except Exception:
            time.sleep(1.5)
    raise RuntimeError("KI-Bilderfassung aktuell nicht erreichbar – bitte Internet prüfen.")
def agent_2_geometer(vis: HeizkoerperVisionErgebnis) -> dict:
    hoehe = int(round((vis.geschaetzte_hoehe_mm or 600) / 50.0) * 50)
    laenge = int(round((vis.sicken_anzahl * 33.333) / 100.0) * 100) if (vis.sicken_anzahl and vis.sicken_anzahl >= 10) else int(round((vis.geschaetzte_laenge_mm or 1000) / 100.0) * 100)
    tiefe = {"Typ 10": 47, "Typ 11": 61, "Typ 20": 66, "Typ 21": 66, "Typ 22": 100, "Typ 33": 155}.get(vis.typ_erkannt, 100)
    return {"bauhoehe_mm": max(200, hoehe), "berechnete_laenge_mm": max(400, laenge), "bautiefe_mm": tiefe}

def agent_3_katalog_pruefung(gruppe: str, typ: str, hoehe_mm: int, laenge_mm: int, tiefe_mm: int, front: str, lagen: int, konv: int, hkv_hersteller: str) -> dict:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT * FROM heizkoerper_katalog WHERE typ LIKE ? AND bauhoehe_mm = ? AND baulaenge_mm = ? LIMIT 1", (f"%{typ}%", hoehe_mm, laenge_mm)).fetchone()
    if not row:
        row = conn.execute("SELECT * FROM heizkoerper_katalog WHERE typ LIKE ? ORDER BY ABS(bauhoehe_mm - ?) + ABS(baulaenge_mm - ?) ASC LIMIT 1", (f"%{typ}%", hoehe_mm, laenge_mm)).fetchone()
    conn.close()
    if not row:
        raise ValueError(f"Heizkörper '{gruppe} / {typ}' ({hoehe_mm}x{laenge_mm} mm) nicht im Katalog gefunden.")
    d = dict(row)
    exakt = (int(d.get("bauhoehe_mm") or 0) == hoehe_mm and int(d.get("baulaenge_mm") or 0) == laenge_mm)
    w75 = float(d.get("leistung_75_65_20") or 0)
    w55 = float(d.get("leistung_55_45_20") or round(w75 * 0.51, 1))
    kq = float(d.get("kq_wert") or round(w75 / 1000.0, 4))
    kc = float(d.get("kc_richtwert") or (1.18 if "Glatt" in front else 1.15))
    return {"typ": typ, "leistung_75_65_20": w75, "leistung_55_45_20": w55, "kq_wert": kq, "kc_wert_richtwert": kc, "kt_wert_standard": 1.0, "k_ges_einheitsskala": round(kq * kc, 4), "anzahl_hkv_pflicht": 2 if laenge_mm >= 2600 else 1, "montage_hoehe_vorgabe": "75 % Bauhöhe" if "Platten" in gruppe else "50–75 % Bauhöhe", "match_prozent": 99.0 if exakt else 85.0, "katalog_quelle": f"DB-Katalog ({d.get('hersteller') or 'DIN'} {d.get('typ')})"}
class KlingelschildErgebnis(BaseModel):
    ist_echtes_klingelschild: bool = Field(description="True bei Klingelschild")
    erkannter_name: str = Field(description="Name")
    begruendung: str = Field(description="Begründung")

def agent_klingelschild_pruefung(bild_bytes: bytes) -> KlingelschildErgebnis:
    client = genai.Client(api_key=get_api_key())
    opt = bild_optimieren(bild_bytes)
    for modell in GEMINI_MODELLE_OCR:
        try:
            res = client.models.generate_content(model=modell, contents=["Prüfe Klingelschild und lies Namen ab.", types.Part.from_bytes(data=opt, mime_type="image/jpeg")], config=types.GenerateContentConfig(response_mime_type="application/json", response_schema=KlingelschildErgebnis, temperature=0.0))
            return res.parsed
        except Exception:
            time.sleep(1.5)
    return KlingelschildErgebnis(ist_echtes_klingelschild=True, erkannter_name="Unleserlich", begruendung="Fallback")

DIN_13757_MEDIUM_CODES = {"04": "Wärmezähler", "06": "Warmwasserzähler", "07": "Wasserzähler", "08": "Heizkostenverteiler", "1A": "Rauchwarnmelder"}

def zerlege_scan_matrix(roh_text: str, hersteller: str = "", funk_modus: str = "OMS / wM-Bus") -> dict:
    raw = str(roh_text or "").strip().upper()
    hst = str(hersteller or "").strip().lower()
    sn, medium = "", ""
    if "lora" in hst or "lora" in funk_modus.lower() or raw.startswith("FZRI0C"):
        m_z = re.search(r"FZRI[0-9A-Z]{2}(\d{8})([0-9A-F]{8})", raw.replace(" ", ""))
        sn = (m_z.group(2) + m_z.group(1)) if m_z else re.sub(r"[^0-9A-F]", "", raw)[:16]
    elif ";" in raw:
        teile = [t.strip() for t in raw.split(";")]
        if len(teile) >= 2 and re.match(r"^\d{8}$", teile[1]):
            sn = teile[1]
        for t in teile:
            if t in DIN_13757_MEDIUM_CODES:
                medium = DIN_13757_MEDIUM_CODES[t]
    elif raw.startswith("S") and "+" in raw:
        m_q = re.match(r"^S(\d{8})\+", raw)
        if m_q:
            sn = m_q.group(1)
    elif "allmess" in hst and re.match(r"^0\d{9}$", raw):
        sn = raw[1:9]
    elif re.match(r"^(FZRI[0-9A-Z]{2}|TG\d{3}[A-Z])(\d{8})$", raw):
        sn = raw[-8:]
    if not sn:
        m_gs1 = re.search(r"\(21\)(\d{8})", raw)
        sn = m_gs1.group(1) if m_gs1 else (re.findall(r"(?<!\d)\d{8}(?!\d)", raw)[-1] if re.findall(r"(?<!\d)\d{8}(?!\d)", raw) else re.sub(r"[^A-Z0-9]", "", raw)[-8:])
    return {"seriennummer": sn, "medium_erkannt": medium}
def pruefe_seriennummer_streng(sn: str, sechser_ausnahme: bool = False) -> tuple[bool, str]:
    s = str(sn or "").strip().upper()
    if not s:
        return False, "Keine Seriennummer erkannt."
    if sechser_ausnahme:
        if re.match(r"^[A-Z0-9]{6}$", s):
            return True, f"Gültige 6-Zeichen-Kennung ({s})"
        return False, f"Ungültig: Bei 6-Zeichen-Ausnahme exakt 6 Buchstaben/Ziffern nötig (aktuell: '{s}')."
    if re.match(r"^\d{8}$", s):
        return True, f"Gültige 8-stellige Seriennummer ({s} · nur Ziffern)"
    return False, f"Ungültig: Exakt 8 Ziffern ohne Buchstaben nötig (aktuell: '{s}')."

class UniversalGeraetScanErgebnis(BaseModel):
    erkannte_sparte: str = Field(description="Sparte")
    ist_gueltiges_geraet: bool = Field(description="True bei Gerät")
    hersteller: str = Field(description="Hersteller")
    modell_bezeichnung: str = Field(description="Modell")
    roh_matrix_text: str = Field(description="DataMatrix-/Barcode-Inhalt")
    seriennummer: str = Field(description="Seriennummer")
    eichjahr_oder_norm: str = Field(description="Eichjahr/Norm")
    zaehlerstand_aktuell: str = Field(description="Zählerstand")
    aes_key_erkannt: str = Field(description="AES-128-Key")
    pruef_hinweis: str = Field(description="Hinweis")

def agent_universal_geraet_scan(bild_bytes: bytes, erwartete_sparte: str = "Heizkostenverteiler") -> UniversalGeraetScanErgebnis:
    client = genai.Client(api_key=get_api_key())
    opt_bytes = bild_optimieren(bild_bytes)
    prompt = f"Erwartete Sparte: '{erwartete_sparte}'. Lies DataMatrix-/QR-/Barcode (roh_matrix_text) exakt aus und extrahiere Seriennummer, Hersteller, Eichjahr, Zählerstand und AES-128-Schlüssel."
    for modell_name in GEMINI_MODELLE_OCR:
        try:
            res = client.models.generate_content(model=modell_name, contents=[prompt, types.Part.from_bytes(data=opt_bytes, mime_type="image/jpeg")], config=types.GenerateContentConfig(response_mime_type="application/json", response_schema=UniversalGeraetScanErgebnis, temperature=0.0))
            parsed = res.parsed
            if parsed:
                quelle = parsed.roh_matrix_text or parsed.seriennummer
                if quelle:
                    z = zerlege_scan_matrix(quelle, parsed.hersteller or erwartete_sparte, erwartete_sparte)
                    if z["seriennummer"]:
                        parsed.seriennummer = z["seriennummer"]
            return parsed
        except Exception:
            time.sleep(1.5)
    return UniversalGeraetScanErgebnis(erkannte_sparte=erwartete_sparte, ist_gueltiges_geraet=True, hersteller="Unbekannt", modell_bezeichnung="-", roh_matrix_text="", seriennummer="", eichjahr_oder_norm="", zaehlerstand_aktuell="", aes_key_erkannt="", pruef_hinweis="Nicht lesbar")