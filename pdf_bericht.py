from datetime import datetime
from fpdf import FPDF
import pandas as pd

def _sauber(text) -> str:
    """Bereinigt Sonderzeichen/Emojis für sauberen PDF-Druck."""
    if text is None:
        return ""
    s = str(text)
    ersetzungen = {
        "🚪": "", "✅": "[OK]", "⚠️": "[!]", "⏳": "", "–": "-", "—": "-",
        "€": "EUR", "ä": "ae", "ö": "oe", "ü": "ue", "Ä": "Ae", "Ö": "Oe", "Ü": "Ue", "ß": "ss"
    }
    for k, v in ersetzungen.items():
        s = s.replace(k, v)
    return s.encode("latin-1", "ignore").decode("latin-1").strip()

def erstelle_weg_protokoll_pdf(df: pd.DataFrame) -> bytes:
    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    # Objektus-Kopfzeile (Dunkelblau #183868)
    pdf.set_fill_color(24, 56, 104)
    pdf.rect(10, 10, 277, 18, "F")
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 14)
    pdf.set_xy(14, 14)
    pdf.cell(0, 10, _sauber("Montageprotokoll fuer Heizkostenverteiler (DIN EN 834)"))

    pdf.set_text_color(40, 40, 40)
    pdf.set_font("Helvetica", "", 9)
    pdf.set_xy(10, 31)
    pdf.cell(0, 6, f"Erstellt am: {datetime.now().strftime('%d.%m.%Y um %H:%M Uhr')}  |  System: Objektus Heizkoerper- & HKV-Scanner")

    # Aufteilen in erfasste Heizkörper und Fehltermine ("NICHT ANGETROFFEN")
    fehl_df = df[df["typ"] == "NICHT ANGETROFFEN"] if "typ" in df.columns else pd.DataFrame()
    hk_df = df[df["typ"] != "NICHT ANGETROFFEN"] if "typ" in df.columns else df

    # Kennzahlen-Kasten
    pdf.set_xy(10, 39)
    pdf.set_font("Helvetica", "B", 10)
    gesamt_kw = round(hk_df["leistung_75_65_20"].sum() / 1000, 2) if not hk_df.empty else 0
    gesamt_hkv = int(hk_df["anzahl_hkv"].sum()) if not hk_df.empty else 0
    pdf.cell(
        0, 8,
        _sauber(f"Zusammenfassung: {len(hk_df)} Heizkoerper erfasst ({gesamt_kw} kW, {gesamt_hkv} HKV)  |  {len(fehl_df)} Wohnungen nicht angetroffen"),
        border=1
    )

    # TABELLE 1: MONTAGEPROTOKOLL & HEIZKÖRPER
    pdf.ln(12)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(24, 56, 104)
    pdf.cell(0, 7, _sauber("1. Montageprotokoll & Heizkoerper-Uebersicht"), ln=True)

    pdf.set_font("Helvetica", "B", 8)
    pdf.set_fill_color(230, 236, 245)
    pdf.set_text_color(0, 0, 0)
    spalten_hk = [("Liegenschaft / Whg.", 58), ("Raum / Lage", 44), ("Typ", 35), ("Masse (mm)", 28), ("Watt", 18), ("K_Ges", 18), ("HKV", 22), ("Montagevorgabe", 54)]
    for titel, breite in spalten_hk:
        pdf.cell(breite, 7, _sauber(titel), border=1, fill=True)
    pdf.ln()

    pdf.set_font("Helvetica", "", 8)
    for _, r in hk_df.iterrows():
        pdf.cell(58, 6, _sauber(f"{r.get('liegenschafts_nr','')} | {r.get('nutzeinheit_whg','')}")[:34], border=1)
        pdf.cell(44, 6, _sauber(f"{r.get('raum_bezeichnung','')} ({r.get('lage_im_raum','')})")[:26], border=1)
        pdf.cell(35, 6, _sauber(r.get("typ", ""))[:20], border=1)
        pdf.cell(28, 6, _sauber(f"{r.get('bauhoehe_mm',0)}x{r.get('baulaenge_mm',0)}"), border=1)
        pdf.cell(18, 6, f"{r.get('leistung_75_65_20',0)} W", border=1)
        pdf.cell(18, 6, f"{r.get('k_ges_faktor',0)}", border=1)
        pdf.cell(22, 6, _sauber(f"{r.get('anzahl_hkv',1)}x {r.get('hkv_hersteller','')}")[:13], border=1)
        pdf.cell(54, 6, _sauber(r.get("montage_vorgabe", ""))[:32], border=1)
        pdf.ln()

    # TABELLE 2: FEHLTERMINE FÜR DIE HAUSVERWALTUNG
    if not fehl_df.empty:
        pdf.ln(8)
        pdf.set_font("Helvetica", "B", 11)
        pdf.set_text_color(217, 65, 78)
        pdf.cell(0, 7, _sauber("2. Nachweis nicht angetroffener Bewohner (Fehltermine inkl. Klingelschild-Beweis)"), ln=True)

        pdf.set_font("Helvetica", "B", 8)
        pdf.set_fill_color(253, 237, 238)
        pdf.set_text_color(0, 0, 0)
        spalten_fehl = [("Liegenschaft / Adresse", 65), ("Wohnung / Nutzer", 50), ("Besuchszeitpunkt", 47), ("Grund & KI-Klingelschild-Nachweis", 115)]
        for titel, breite in spalten_fehl:
            pdf.cell(breite, 7, _sauber(titel), border=1, fill=True)
        pdf.ln()

        pdf.set_font("Helvetica", "", 8)
        for _, r in fehl_df.iterrows():
            pdf.cell(65, 6, _sauber(f"{r.get('liegenschafts_nr','')} | {r.get('strasse_hausnr','')}")[:38], border=1)
            pdf.cell(50, 6, _sauber(r.get("nutzeinheit_whg", ""))[:28], border=1)
            pdf.cell(47, 6, _sauber(r.get("montage_vorgabe", ""))[:27], border=1)
            pdf.cell(115, 6, _sauber(r.get("notiz", ""))[:68], border=1)
            pdf.ln()

    return bytes(pdf.output())
