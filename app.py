import os
from datetime import datetime
import pandas as pd
import streamlit as st
from fpdf import FPDF

from ki_motor import (
    bild_optimieren, agent_1_vision, agent_2_geometer,
    agent_3_katalog_pruefung, agent_klingelschild_pruefung,
    agent_hkv_geraet_scan, init_db
)

st.set_page_config(
    page_title="Objektus | Heizkörper- & HKV-Erfassung",
    page_icon="🏢",
    layout="wide",
    initial_sidebar_state="collapsed"
)

init_db()

st.markdown("""
<style>
    .stApp { background-color: #F4F7FB; }
    h1, h2, h3 { color: #183868 !important; font-family: 'Segoe UI', sans-serif; }
    .stButton > button { border-radius: 8px; font-weight: 600; min-height: 44px; }
    .stButton > button[kind="primary"] { background-color: #183868; border-color: #183868; color: #FFFFFF; }
    .objektus-banner {
        background: linear-gradient(90deg, #183868 0%, #244E8E 100%);
        color: white; padding: 14px 20px; border-radius: 10px; margin-bottom: 16px;
        box-shadow: 0 2px 6px rgba(24,56,104,0.18);
    }
    .recht-box {
        background-color: #EAF1FA; border-left: 4px solid #183868;
        padding: 10px 14px; border-radius: 6px; font-size: 0.9rem; margin: 8px 0;
    }
</style>
""", unsafe_allow_html=True)

import json
import urllib.request
import urllib.parse

class DirekterSupabaseClient:
    def __init__(self, url: str, key: str):
        self.base_url = url.rstrip("/") + "/rest/v1"
        self.headers = {
            "apikey": key,
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "Prefer": "return=representation"
        }

    def table(self, tabellen_name: str):
        return _RestQuery(self.base_url, self.headers, tabellen_name)

class _RestQuery:
    def __init__(self, base_url: str, headers: dict, tabelle: str):
        self.url = f"{base_url}/{tabelle}"
        self.headers = headers
        self.params = []
        self.method = "GET"
        self.payload = None

    def select(self, cols: str = "*"):
        self.params.append(f"select={urllib.parse.quote(cols)}")
        return self

    def order(self, col: str, desc: bool = False):
        self.params.append(f"order={col}.{'desc' if desc else 'asc'}")
        return self

    def eq(self, col: str, val):
        self.params.append(f"{col}=eq.{urllib.parse.quote(str(val))}")
        return self

    def update(self, daten: dict):
        self.method = "PATCH"
        self.payload = json.dumps(daten).encode("utf-8")
        return self

    def insert(self, daten: dict):
        self.method = "POST"
        self.payload = json.dumps(daten).encode("utf-8")
        return self

    def execute(self):
        full_url = self.url + ("?" + "&".join(self.params) if self.params else "")
        req = urllib.request.Request(full_url, data=self.payload, headers=self.headers, method=self.method)
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                raw = resp.read().decode("utf-8")
                class _Res:
                    data = json.loads(raw) if raw else []
                return _Res()
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"Supabase HTTP {e.code} ({full_url}): {err_body[:300]}")

@st.cache_resource
def get_supabase():
    url = str(st.secrets["SUPABASE_URL"]).strip()
    if not url.startswith("http"):
        url = "https://" + url
    key = str(st.secrets["SUPABASE_KEY"]).strip()
    return DirekterSupabaseClient(url, key)

supabase = get_supabase()

def format_de_zahl(val, nachkomma: int = 3) -> str:
    try:
        return f"{float(val):.{nachkomma}f}".replace(".", ",")
    except Exception:
        return "-"

def erstelle_montage_pdf(df_protokoll: pd.DataFrame, liegenschaft: str) -> bytes:
    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.add_page()
    pdf.set_fill_color(24, 56, 104)
    pdf.rect(0, 0, 297, 22, "F")
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 14, "OBJEKTUS - Revisionssicheres Montage- & Erfassungsprotokoll (DIN EN 834 / HeizkostenV)", ln=1, align="L")
    pdf.set_text_color(30, 30, 30)
    pdf.set_font("Helvetica", "", 10)
    pdf.ln(4)
    pdf.cell(0, 7, f"Liegenschaft: {liegenschaft} | Erstellt am: {datetime.now().strftime('%d.%m.%Y %H:%M Uhr')} | Positionen: {len(df_protokoll)}", ln=1)
    pdf.ln(2)
    spalten = [("NE / Whg", 28), ("Raum / Lage", 36), ("Heizkoerper-Typ", 44), ("Masse (mm)", 28), ("Watt 75/65", 22), ("KQ / KC", 26), ("HKV-Herst. & SN", 45), ("Status & Zeitstempel", 48)]
    pdf.set_fill_color(230, 238, 248)
    pdf.set_font("Helvetica", "B", 8)
    for titel, breite in spalten:
        pdf.cell(breite, 8, titel, border=1, fill=True)
    pdf.ln()
    pdf.set_font("Helvetica", "", 8)
    for _, r in df_protokoll.iterrows():
        ne = str(r.get("nutzungseinheit") or r.get("sap_equipment_id") or "-")[:16]
        raum = f"{r.get('raum_bezeichnung') or '-'} ({r.get('montage_ort') or '-'})"[:22]
        typ = str(r.get("typ") or "-")[:26]
        masse = f"{r.get('bauhoehe_mm') or 0}x{r.get('baulaenge_mm') or 0}x{r.get('bautiefe_mm') or 0}"
        watt = f"{r.get('leistung_75_65_20') or 0} W"
        kq_kc = f"{format_de_zahl(r.get('kq_wert'), 3)} / {format_de_zahl(r.get('kc_wert'), 2)}"
        hkv_info = f"{r.get('hkv_hersteller') or '-'} | {r.get('hkv_seriennummer') or '-'}"[:27]
        stat = f"{r.get('pruef_status') or '-'} ({str(r.get('erfasst_am') or '')[:16]})"[:30]
        for val, (_, breite) in zip([ne, raum, typ, masse, watt, kq_kc, hkv_info, stat], spalten):
            pdf.cell(breite, 7, val, border=1)
        pdf.ln()
    return bytes(pdf.output())

st.markdown("""
<div class="objektus-banner">
    <div style="font-size:1.35rem; font-weight:700;">🏢 OBJEKTUS | Heizkörper- & HKV-Bestandsaufnahme</div>
    <div style="font-size:0.88rem; opacity:0.9;">Rechtssichere Erfassung nach DIN EN 442, DIN EN 834, MessEG/MessEV & HeizkostenV</div>
</div>
""", unsafe_allow_html=True)

tab_monteur, tab_buero = st.tabs(["👷 Monteur vor Ort (Checkliste & Scan)", "🖥️ Büro-Zentrale (Prüfung, SAP & PDF)"])

@st.cache_data(ttl=20)
def lade_daten():
    res = supabase.table("gescannte_heizkoerper_sap").select("*").order("id", desc=False).execute()
    return pd.DataFrame(res.data) if res.data else pd.DataFrame()

df_alle = lade_daten()
if not df_alle.empty:
    for sp in ["liegenschaft", "haus_bezeichnung", "nutzungseinheit", "raum_bezeichnung", "montage_ort", "hkv_seriennummer", "erfasst_am", "notiz"]:
        if sp not in df_alle.columns:
            df_alle[sp] = ""
with tab_monteur:
    if df_alle.empty:
        st.info("Noch keine Liegenschafts-Checkliste angelegt. Bitte zuerst in der Büro-Zentrale eine Liegenschaft importieren oder anlegen.")
    else:
        df_plan = df_alle[~df_alle["erfassungs_herkunft"].astype(str).str.contains("KATALOG-STAMMDATEN", na=False)].copy()
        liegenschaften = sorted([x for x in df_plan["liegenschaft"].dropna().unique() if str(x).strip()])
        if not liegenschaften:
            st.info("Keine aktiven Liegenschaften gefunden.")
        else:
            sel_lieg = st.selectbox("1️⃣ Liegenschaft wählen", liegenschaften, key="sel_lieg_monteur")
            df_l = df_plan[df_plan["liegenschaft"] == sel_lieg]
            haeuser = sorted([x for x in df_l["haus_bezeichnung"].dropna().unique() if str(x).strip()]) or ["Haupthaus"]
            sel_haus = st.selectbox("2️⃣ Haus / Eingang wählen", haeuser, key="sel_haus_monteur")
            df_h = df_l[df_l["haus_bezeichnung"].fillna("Haupthaus") == sel_haus]
            wohnungen = sorted([x for x in df_h["nutzungseinheit"].dropna().unique() if str(x).strip()])
            if not wohnungen:
                st.warning("In diesem Haus sind noch keine Wohnungen (NE) hinterlegt.")
            else:
                whg_labels = {}
                for w in wohnungen:
                    sub_w = df_h[df_h["nutzungseinheit"] == w]
                    gesamt_hk = len(sub_w)
                    erledigt_hk = len(sub_w[sub_w["pruef_status"].astype(str).str.contains("Freigegeben|Büro|Fehltermin|Montiert", na=False)])
                    ampel = "🟢" if erledigt_hk == gesamt_hk else ("🟡" if erledigt_hk > 0 else "🔴")
                    whg_labels[f"{ampel} {w} ({erledigt_hk}/{gesamt_hk} erledigt)"] = w
                sel_whg_label = st.selectbox("3️⃣ Wohnung (NE) wählen", list(whg_labels.keys()), key="sel_whg_monteur")
                sel_whg = whg_labels[sel_whg_label]
                df_w = df_h[df_h["nutzungseinheit"] == sel_whg]

                with st.expander("🚪 Niemand angetroffen? Gerichtsfesten Fehltermin dokumentieren"):
                    klingel_foto = st.file_uploader("Klingelschild / Türschild fotografieren (Beweisfoto nach § 556 BGB)", type=["jpg", "jpeg", "png", "webp", "heic"], key=f"klingel_{sel_lieg}_{sel_whg}")
                    if klingel_foto and st.button("📸 Fehltermin mit Klingelschild-Check speichern", type="primary", use_container_width=True):
                        with st.spinner("Prüfe Klingelschild auf Echtheit..."):
                            k_res = agent_klingelschild_pruefung(klingel_foto.getvalue())
                            if not k_res.ist_echtes_klingelschild:
                                st.error(f"🚨 Foto abgelehnt: {k_res.begruendung}")
                            else:
                                zeit_jetzt = datetime.now().strftime("%d.%m.%Y %H:%M:%S")
                                for _, r_ft in df_w.iterrows():
                                    supabase.table("gescannte_heizkoerper_sap").update({
                                        "pruef_status": f"Fehltermin dokumentiert ({k_res.erkannter_name})",
                                        "erfasst_am": zeit_jetzt,
                                        "notiz": f"Klingelschild verifiziert: {k_res.erkannter_name}"
                                    }).eq("id", int(r_ft["id"])).execute()
                                st.cache_data.clear()
                                st.success(f"✅ Fehltermin für {sel_whg} ({k_res.erkannter_name}) um {zeit_jetzt} gespeichert!")
                                st.rerun()

                st.markdown(f"### 4️⃣ Heizkörper in **{sel_whg}**")
                offene_id_param = st.query_params.get("offen", "")

                for _, vorlage in df_w.iterrows():
                    hk_id = int(vorlage["id"])
                    raum = str(vorlage.get("raum_bezeichnung") or "Raum")
                    ort = str(vorlage.get("montage_ort") or "-")
                    status_aktuell = str(vorlage.get("pruef_status") or "Offen")
                    ist_fertig = any(x in status_aktuell for x in ["Freigegeben", "Büro", "Montiert"])
                    icon = "✅" if ist_fertig else "⏳"

                    with st.expander(f"{icon} {raum} ({ort}) – {vorlage.get('typ') or 'Heizkörper'} | {status_aktuell}", expanded=(str(hk_id) == str(offene_id_param))):
                        st.query_params["offen"] = str(hk_id)
                        st.markdown("**1. Heizkörper fotografieren (1–2 Fotos, auch im engen Bad):**")
                        hk_fotos = st.file_uploader("Heizkörper-Foto(s) aufnehmen", type=["jpg", "jpeg", "png", "webp", "heic"], accept_multiple_files=True, key=f"hk_up_{hk_id}")
                        if hk_fotos and st.button("🤖 Heizkörper-Typ & Maße per KI erkennen", key=f"hk_btn_{hk_id}", type="primary", use_container_width=True):
                            with st.spinner("Analysiere Heizkörper nach DIN EN 442 & DIN EN 834..."):
                                try:
                                    opt_bilder = [bild_optimieren(f.getvalue()) for f in hk_fotos]
                                    vis = agent_1_vision(opt_bilder)
                                    geo = agent_2_geometer(vis)
                                    kat = agent_3_katalog_pruefung(
                                        vis.heizkoerper_gruppe, vis.typ_erkannt,
                                        geo["bauhoehe_mm"], geo["berechnete_laenge_mm"], geo["bautiefe_mm"],
                                        vis.front_beschaffenheit, vis.anzahl_lagen, vis.anzahl_konvektoren,
                                        str(vorlage.get("hkv_hersteller") or "Engelmann")
                                    )
                                    st.session_state[f"scan_res_{hk_id}"] = {"vis": vis.model_dump(), "geo": geo, "kat": kat}
                                    st.success(f"Erkannt: **{vis.heizkoerper_gruppe} – {kat['typ']}** ({geo['bauhoehe_mm']}×{geo['berechnete_laenge_mm']}×{geo['bautiefe_mm']} mm) | Match: **{kat['match_prozent']} %**")
                                except Exception as ex:
                                    st.error(f"Fehler beim Foto-Scan: {ex}")
                        scan_data = st.session_state.get(f"scan_res_{hk_id}")
                        if scan_data:
                            kat = scan_data["kat"]
                            st.markdown(f"""
                            <div class="recht-box">
                                <b>📐 DIN-EN-834-Montagevorgabe:</b><br>
                                • Pflicht-HKV: <b>{kat['anzahl_hkv_pflicht']} Gerät(e)</b> | KQ: <b>{format_de_zahl(kat['kq_wert'], 4)}</b> | KC: <b>{format_de_zahl(kat['kc_wert_richtwert'], 3)}</b> | K_Ges: <b>{format_de_zahl(kat['k_ges_einheitsskala'], 4)}</b><br>
                                • Montagehöhe: <b>{kat['montage_hoehe_vorgabe']}</b> | Breite: <b>{kat['montage_breite_vorgabe']}</b>
                            </div>
                            """, unsafe_allow_html=True)

                        st.markdown("**2. Heizkostenverteiler (HKV) scannen (DIN EN 834 / OMS):**")
                        hkv_foto = st.file_uploader("HKV-Typenschild / Barcode fotografieren (Engelmann, Qundis, Allmess, alle Marken)", type=["jpg", "jpeg", "png", "webp", "heic"], key=f"hkv_up_{hk_id}")
                        if hkv_foto and st.button("📟 HKV-Hersteller & Seriennummer auslesen", key=f"hkv_btn_{hk_id}", use_container_width=True):
                            with st.spinner("Prüfe HKV nach DIN EN 834 / OMS..."):
                                hkv_res = agent_hkv_geraet_scan(hkv_foto.getvalue())
                                if not hkv_res.ist_echter_hkv:
                                    st.error(f"🚨 Kein Heizkostenverteiler erkannt! ({hkv_res.pruef_hinweis})")
                                else:
                                    st.session_state[f"hkv_sn_{hk_id}"] = hkv_res.seriennummer
                                    st.session_state[f"hkv_hst_{hk_id}"] = f"{hkv_res.hkv_hersteller} [{hkv_res.hersteller_kuerzel_din}]"
                                    st.success(f"✅ **{hkv_res.hkv_hersteller} [{hkv_res.hersteller_kuerzel_din}] – {hkv_res.geraete_modell}** ({hkv_res.messprinzip_din}) | SN: **{hkv_res.seriennummer or 'bitte manuell prüfen'}**")

                        c_h1, c_h2 = st.columns([1, 2])
                        hkv_wahl = c_h1.text_input("HKV-Hersteller", value=st.session_state.get(f"hkv_hst_{hk_id}", str(vorlage.get("hkv_hersteller") or "Engelmann")), key=f"hkv_hst_in_{hk_id}")
                        hkv_sn_wahl = c_h2.text_input("HKV-Seriennummer (Pflicht)", value=st.session_state.get(f"hkv_sn_{hk_id}", str(vorlage.get("hkv_seriennummer") or "")), placeholder="z. B. 48291045", key=f"hkv_sn_in_{hk_id}")

                        st.markdown("**3. Monteur-Entscheidung vor Ort (Tauschbarkeit & Situation):**")
                        mc1, mc2, mc3 = st.columns(3)
                        if mc1.button("✅ Direkt tauschbar", key=f"t_ok_{hk_id}", use_container_width=True):
                            st.session_state[f"tausch_{hk_id}"] = "Direkt tauschbar (Standard-Montage)"
                        if mc2.button("⚠️ Sonder-HKV / Klemmung", key=f"t_so_{hk_id}", use_container_width=True):
                            st.session_state[f"tausch_{hk_id}"] = "Sonder-HKV / Bolzenschweißen prüfen"
                        if mc3.button("🚫 Verbaut / Nicht zugänglich", key=f"t_no_{hk_id}", use_container_width=True):
                            st.session_state[f"tausch_{hk_id}"] = "Verbaut / Nicht zugänglich"

                        tausch_akt = st.session_state.get(f"tausch_{hk_id}", "Direkt tauschbar (Standard-Montage)")
                        st.caption(f"Aktuelle Bewertung: **{tausch_akt}**")
                        notiz_akt = st.text_input("Baustellen-Notiz / Hindernis", value=str(vorlage.get("notiz") or ""), placeholder="Optional: z. B. Schrank vor Heizkörper...", key=f"notiz_{hk_id}")
                        din_bestaetigt = st.checkbox("Ich bestätige die fachgerechte HKV-Zuordnung & Montagepunkt-Prüfung nach DIN EN 834", value=True, key=f"din_ok_{hk_id}")

                        if st.button("💾 Rechtssicher speichern & abschließen", key=f"save_{hk_id}", type="primary", use_container_width=True):
                            if not din_bestaetigt:
                                st.error("Bitte bestätige kurz die Prüfung nach DIN EN 834.")
                            else:
                                zeit_jetzt = datetime.now().strftime("%d.%m.%Y %H:%M:%S")
                                update_daten = {
                                    "hkv_hersteller": hkv_wahl.strip() or "Engelmann",
                                    "hkv_seriennummer": hkv_sn_wahl.strip(),
                                    "notiz": f"[{tausch_akt}] {notiz_akt}".strip(),
                                    "erfasst_am": zeit_jetzt,
                                }
                                if scan_data:
                                    geo = scan_data["geo"]
                                    kat = scan_data["kat"]
                                    freigabe_ok = kat["match_prozent"] >= 90.0 and "Direkt tauschbar" in tausch_akt
                                    update_daten.update({
                                        "typ": kat["typ"], "bauhoehe_mm": geo["bauhoehe_mm"], "baulaenge_mm": geo["berechnete_laenge_mm"],
                                        "bautiefe_mm": geo["bautiefe_mm"], "leistung_75_65_20": kat["leistung_75_65_20"],
                                        "leistung_55_45_20": kat["leistung_55_45_20"], "kq_wert": kat["kq_wert"],
                                        "kc_wert": kat["kc_wert_richtwert"], "kt_wert": kat["kt_wert_standard"],
                                        "k_ges_faktor": kat["k_ges_einheitsskala"], "anzahl_hkv": kat["anzahl_hkv_pflicht"],
                                        "pruef_status": f"Freigegeben ({kat['match_prozent']}%)" if freigabe_ok else f"Büro-Prüfung ({kat['match_prozent']}%)"
                                    })
                                else:
                                    update_daten["pruef_status"] = "Montiert / Erfasst (Vor Ort)" if "Direkt tauschbar" in tausch_akt else "Büro-Prüfung (Sonderfall)"
                                supabase.table("gescannte_heizkoerper_sap").update(update_daten).eq("id", hk_id).execute()
                                st.cache_data.clear()
                                st.success(f"✅ Position '{raum}' um {zeit_jetzt} rechtssicher gespeichert!")
                                st.rerun()
with tab_buero:
    st.subheader("🖥️ Büro-Zentrale: Qualitätskontrolle, Freigabe & Abrechnungs-Export")
    if df_alle.empty:
        st.info("Noch keine Datensätze vorhanden.")
    else:
        df_buero = df_alle[~df_alle["erfassungs_herkunft"].astype(str).str.contains("KATALOG-STAMMDATEN", na=False)].copy()
        filter_status = st.radio("Filter:", ["Alle Positionen", "⚠️ Nur Büro-Prüfung (< 90 % / Sonderfälle)", "✅ Nur Freigegebene"], horizontal=True)
        if "Büro-Prüfung" in filter_status:
            df_buero = df_buero[df_buero["pruef_status"].astype(str).str.contains("Büro-Prüfung", na=False)]
        elif "Freigegebene" in filter_status:
            df_buero = df_buero[df_buero["pruef_status"].astype(str).str.contains("Freigegeben|Montiert", na=False)]

        anzeige = pd.DataFrame({
            "ID": df_buero["id"], "Liegenschaft": df_buero["liegenschaft"], "NE": df_buero["nutzungseinheit"],
            "Raum": df_buero["raum_bezeichnung"].astype(str).str.replace("Wohnzimmer", "WZ").str.replace("Schlafzimmer", "SLZ").str.replace("Küche", "KÜ").str.replace("Badezimmer", "BAD"),
            "Lage": df_buero["montage_ort"].astype(str).str.replace("Links", "li").str.replace("Rechts", "re"),
            "Typ": df_buero["typ"],
            "H×L×T (mm)": df_buero["bauhoehe_mm"].astype(str) + "×" + df_buero["baulaenge_mm"].astype(str) + "×" + df_buero["bautiefe_mm"].astype(str),
            "Watt": df_buero["leistung_75_65_20"],
            "KQ": df_buero["kq_wert"].apply(lambda x: format_de_zahl(x, 3)),
            "KC": df_buero["kc_wert"].apply(lambda x: format_de_zahl(x, 2)),
            "HKV & SN": df_buero["hkv_hersteller"].astype(str) + " | " + df_buero["hkv_seriennummer"].astype(str),
            "Status": df_buero["pruef_status"], "Erfasst am": df_buero["erfasst_am"], "Notiz": df_buero["notiz"]
        })
        st.dataframe(anzeige, use_container_width=True, hide_index=True)

        pruef_faelle = df_buero[df_buero["pruef_status"].astype(str).str.contains("Büro-Prüfung", na=False)]
        if not pruef_faelle.empty:
            st.markdown("---")
            st.markdown("#### 🔍 Offenen Prüf-Fall im Büro rechtssicher freigeben")
            sel_id = st.selectbox("Datensatz-ID wählen:", pruef_faelle["id"].tolist())
            row = pruef_faelle[pruef_faelle["id"] == sel_id].iloc[0]
            b1, b2, b3, b4 = st.columns(4)
            b_grp = b1.selectbox("Baugruppe", ["Plattenheizkörper", "Röhrenradiator", "Badheizkörper", "Konvektor", "Stahl-Gliederradiator", "Guss-Gliederradiator"])
            b_typ = b2.text_input("Exakter Typ (EN 442)", value=str(row.get("typ") or "Typ 22"))
            b_prof = b3.selectbox("Profil", ["Profiliert", "Glatt"])
            b_sn = b4.text_input("HKV-Seriennummer prüfen", value=str(row.get("hkv_seriennummer") or ""))
            if st.button("✅ Im Büro prüfen, KQ/KC neu berechnen & rechtssicher freigeben", type="primary"):
                neu_calc = agent_3_katalog_pruefung(b_grp, b_typ, int(row["bauhoehe_mm"]), int(row["baulaenge_mm"]), int(row["bautiefe_mm"]), "", 2, 2, str(row.get("hkv_hersteller") or "Engelmann"))
                supabase.table("gescannte_heizkoerper_sap").update({
                    "typ": b_typ,
                    "hkv_seriennummer": b_sn.strip(),
                    "kq_wert": neu_calc["kq_wert"],
                    "kc_wert": neu_calc["kc_wert_richtwert"],
                    "pruef_status": "Freigegeben (Büro-Check)"
                }).eq("id", int(sel_id)).execute()
                st.cache_data.clear()
                st.success("✅ Datensatz erfolgreich im Büro geprüft und freigegeben!")
                st.rerun()