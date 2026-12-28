import io
import json
import urllib.parse
import urllib.request
from datetime import datetime
import pandas as pd
import streamlit as st
from fpdf import FPDF
from PIL import Image

from ki_motor import (
    agent_1_vision, agent_2_geometer,
    agent_3_katalog_pruefung, agent_klingelschild_pruefung,
    agent_universal_geraet_scan, init_db
)

st.set_page_config(
    page_title="objektus | sap serviceabruf & gerätemontage",
    page_icon="🏢",
    layout="wide",
    initial_sidebar_state="collapsed"
)

init_db()

st.markdown("""
<style>
    .stApp { background-color: #F4F7FB; }
    h1, h2, h3 { color: #183868 !important; font-family: 'Segoe UI', sans-serif; }
    .stButton > button { border-radius: 8px; font-weight: 600; min-height: 46px; }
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
    .geraet-badge {
        display: inline-flex; align-items: center; gap: 10px;
        background: #FFFFFF; border: 1px solid #CBD5E1; border-left: 5px solid #183868;
        padding: 8px 14px; border-radius: 8px; margin-bottom: 8px; font-weight: 600; color: #183868;
    }
    [data-testid="stFileUploaderDropzoneInstructions"] small { display: none !important; }
    [data-testid="stFileUploaderDropzoneInstructions"]::after {
        content: "Foto aufnehmen oder Bild wählen (automatisch max. 280 KB)";
        font-size: 0.8rem; color: #4A5568;
    }
</style>
""", unsafe_allow_html=True)

GERAETE_SVGS = {
    "Heizkostenverteiler": '<svg width="34" height="34" viewBox="0 0 36 36" fill="none"><rect x="9" y="3" width="18" height="30" rx="3" fill="#E2E8F0" stroke="#183868" stroke-width="2"/><rect x="12" y="7" width="12" height="7" rx="1" fill="#183868"/><text x="14" y="12.5" fill="#FFFFFF" font-size="5" font-family="monospace">HKV</text><circle cx="18" cy="21" r="2.2" fill="#183868"/><line x1="13" y1="27" x2="23" y2="27" stroke="#64748B" stroke-width="1.5"/></svg>',
    "Wasserzähler": '<svg width="34" height="34" viewBox="0 0 36 36" fill="none"><rect x="2" y="15" width="32" height="6" rx="1" fill="#94A3B8"/><circle cx="18" cy="18" r="11" fill="#E0F2FE" stroke="#0284C7" stroke-width="2.2"/><rect x="12" y="13" width="12" height="5" rx="1" fill="#FFFFFF" stroke="#0284C7" stroke-width="1"/><circle cx="18" cy="22" r="2" fill="#0284C7"/></svg>',
    "Wärmezähler": '<svg width="34" height="34" viewBox="0 0 36 36" fill="none"><rect x="6" y="4" width="24" height="18" rx="3" fill="#FEF3C7" stroke="#D97706" stroke-width="2"/><rect x="10" y="8" width="16" height="6" rx="1" fill="#D97706"/><text x="12" y="13" fill="#FFFFFF" font-size="5" font-family="monospace">WMZ</text><path d="M12 22V31M24 22V31" stroke="#DC2626" stroke-width="2" stroke-linecap="round"/><circle cx="12" cy="31" r="2" fill="#DC2626"/><circle cx="24" cy="31" r="2" fill="#2563EB"/></svg>',
    "Rauchwarnmelder": '<svg width="34" height="34" viewBox="0 0 36 36" fill="none"><circle cx="18" cy="18" r="14" fill="#F8FAFC" stroke="#334155" stroke-width="2"/><circle cx="18" cy="18" r="9" fill="none" stroke="#94A3B8" stroke-width="1.5" stroke-dasharray="3 2"/><circle cx="18" cy="18" r="2.5" fill="#DC2626"/></svg>'
}

SPARTE_KURZ = {
    "Heizkostenverteiler": "[HKV]",
    "Wasserzähler": "[WZ]",
    "Wärmezähler": "[WMZ]",
    "Rauchwarnmelder": "[RWM]"
}

def zeige_geraete_badge(sparte: str, sap_eq_nr: str, raum: str):
    svg = GERAETE_SVGS.get(sparte, GERAETE_SVGS["Heizkostenverteiler"])
    st.markdown(
        f'<div class="geraet-badge">{svg}<div>'
        f'<div style="font-size:0.98rem;">{sparte} <span style="color:#475569; font-weight:500;">({sap_eq_nr})</span></div>'
        f'<div style="font-size:0.8rem; color:#475569; font-weight:400;">Einbauort: {raum}</div>'
        f'</div></div>',
        unsafe_allow_html=True
    )
def foto_auf_max_kb(bild_bytes: bytes, max_kb: int = 280) -> bytes:
    with Image.open(io.BytesIO(bild_bytes)) as img:
        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")
        w, h = img.size
        if max(w, h) > 1024:
            faktor = 1024.0 / float(max(w, h))
            img = img.resize((int(w * faktor), int(h * faktor)), Image.Resampling.LANCZOS)
        daten = bild_bytes
        for qual in (85, 70, 55, 40):
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=qual, optimize=True)
            daten = buf.getvalue()
            if len(daten) <= max_kb * 1024:
                return daten
        return daten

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
            raise RuntimeError(f"Supabase HTTP {e.code}: {err_body[:250]}")

@st.cache_resource
def get_supabase():
    url = str(st.secrets["SUPABASE_URL"]).strip()
    if not url.startswith("http"):
        url = "https://" + url
    return DirekterSupabaseClient(url, str(st.secrets["SUPABASE_KEY"]).strip())

supabase = get_supabase()

def format_de_zahl(val, nachkomma: int = 3) -> str:
    try:
        return f"{float(val):.{nachkomma}f}".replace(".", ",")
    except Exception:
        return "-"

VISUALTHERM_GRUPPEN = [
    "Plattenheizkörper", "Stahl-Gliederradiator", "Guss-Gliederradiator",
    "Röhrenradiator", "Badheizkörper", "Konvektor",
    "Design- & Vertikalheizkörper", "Sockel- & Heizleiste", "Sonder- / Rippenrohrheizkörper"
]

def erstelle_montage_pdf(df_protokoll: pd.DataFrame, titel_info: str) -> bytes:
    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.add_page()
    pdf.set_fill_color(24, 56, 104)
    pdf.rect(0, 0, 297, 22, "F")
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 14, "OBJEKTUS - SAP Serviceabruf & Verortungs-Protokoll (HKV / Wasser / Waerme / RWM)", ln=1, align="L")
    pdf.set_text_color(30, 30, 30)
    pdf.set_font("Helvetica", "", 9)
    pdf.ln(3)
    pdf.cell(0, 6, f"Auftrag / Liegenschaft: {titel_info} | Stand: {datetime.now().strftime('%d.%m.%Y %H:%M Uhr')} | Equipments: {len(df_protokoll)}", ln=1)
    pdf.ln(2)
    spalten = [("SAP-Call", 22), ("Nutzereinheit", 34), ("Raum (m2)", 30), ("Sparte", 26), ("Herst. & SN", 48), ("Modell / Typ", 42), ("Stand / Faktor", 32), ("Status & Zeit", 43)]
    pdf.set_fill_color(230, 238, 248)
    pdf.set_font("Helvetica", "B", 8)
    for titel, breite in spalten:
        pdf.cell(breite, 8, titel, border=1, fill=True)
    pdf.ln()
    pdf.set_font("Helvetica", "", 8)
    for _, r in df_protokoll.iterrows():
        sc = str(r.get("sap_serviceabruf_id") or "-")[:12]
        ne = f"{r.get('nutzungseinheit') or '-'} ({r.get('geschoss_lage') or ''})"[:20]
        qm = f"{r.get('raum_flaeche_qm') or 0}m2"
        rm = f"{r.get('raum_bezeichnung') or '-'} ({qm})"[:18]
        sp = str(r.get("geraete_sparte") or "HKV")[:15]
        sn = f"{r.get('hkv_hersteller') or '-'} | {r.get('hkv_seriennummer') or '-'}"[:28]
        tp = str(r.get("typ") or "-")[:25]
        fk = f"KQ:{format_de_zahl(r.get('kq_wert'),2)}/KC:{format_de_zahl(r.get('kc_wert'),2)}" if sp == "Heizkostenverteiler" else f"Stand:{r.get('zaehlerstand_neu') or '-'}"
        st_txt = f"{r.get('pruef_status') or '-'} ({str(r.get('erfasst_am') or '')[:10]})"[:26]
        for val, (_, breite) in zip([sc, ne, rm, sp, sn, tp, fk, st_txt], spalten):
            pdf.cell(breite, 7, val, border=1)
        pdf.ln()
    return bytes(pdf.output())
st.markdown("""
<div class="objektus-banner" style="display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:12px;">
    <div style="display:flex; align-items:center; gap:14px;">
        <div style="background:#FFFFFF; padding:6px 14px; border-radius:8px; display:inline-flex; align-items:center; box-shadow:0 1px 4px rgba(0,0,0,0.12);">
    <svg width="168" height="44" viewBox="0 0 210 56" fill="none" xmlns="http://w3.org">
        <defs>
            <linearGradient id="objArcGrad" x1="20" y1="6" x2="20" y2="50" gradientUnits="userSpaceOnUse">
                <stop offset="0%" stop-color="#183868"/>
                <stop offset="52%" stop-color="#274E8A"/>
                <stop offset="100%" stop-color="#C0392B"/>
            </linearGradient>
        </defs>
        <!-- Äußerer großer Halbkreis-Bogen (Dunkelblau zu Rot) -->
        <path d="M 38 7 A 23 23 0 1 0 38 49" stroke="url(#objArcGrad)" stroke-width="3.6" stroke-linecap="round" fill="none"/>
        <!-- Innerer kleinerer Halbkreis-Bogen (Petrol / Türkisblau) -->
        <path d="M 36 14 A 15 15 0 1 0 36 42" stroke="#2D7A7E" stroke-width="3.0" stroke-linecap="round" fill="none"/>
        <!-- Kleingeschriebener Schriftzug objektus -->
        <text x="27" y="36" fill="#183868" font-family="'Segoe UI', Arial, sans-serif" font-size="27" font-weight="700" letter-spacing="-0.5">objektus</text>
    </svg>
</div>
    </div>
    <div style="font-size:0.86rem; opacity:0.95;">sap business one außendienst · heizkostenverteiler · wasserzähler · wärmezähler · rauchwarnmelder</div>
</div>
    <div style="font-size:0.85rem; opacity:0.92;">sap business one außendienst · heizkostenverteiler · wasserzähler · wärmezähler · rauchwarnmelder</div>
</div>
""", unsafe_allow_html=True)

tab_monteur, tab_buero = st.tabs(["👷 Monteur vor Ort (SAP-Serviceabruf & Scan)", "🖥️ Büro-Zentrale & SAP B1 Sync"])

@st.cache_data(ttl=15)
def lade_daten():
    res = supabase.table("gescannte_heizkoerper_sap").select("*").order("id", desc=False).execute()
    return pd.DataFrame(res.data) if res.data else pd.DataFrame()

df_alle = lade_daten()
if not df_alle.empty:
    for sp in ["sap_serviceabruf_id", "liegenschaft", "haus_bezeichnung", "nutzungseinheit", "geschoss_lage", "raum_bezeichnung", "montage_ort", "geraete_sparte", "hkv_seriennummer", "erfasst_am", "notiz", "zaehlerstand_alt", "zaehlerstand_neu", "eichjahr_baujahr"]:
        if sp not in df_alle.columns:
            df_alle[sp] = ""
    if "raum_flaeche_qm" not in df_alle.columns:
        df_alle["raum_flaeche_qm"] = 0

with tab_monteur:
    if df_alle.empty:
        st.info("Noch keine SAP-Serviceabrufe eingespielt. Bitte in der Büro-Zentrale einen SAP-Serviceabruf importieren.")
    else:
        df_plan = df_alle[~df_alle["erfassungs_herkunft"].astype(str).str.contains("KATALOG-STAMMDATEN", na=False)].copy()
        df_plan["sap_call_label"] = df_plan.apply(lambda r: f"{r['sap_serviceabruf_id'] or 'SAP-CALL'} | {r['liegenschaft'] or 'Liegenschaft'}", axis=1)
        service_abrufe = sorted(df_plan["sap_call_label"].unique().tolist())

        st.markdown("### 1️⃣ SAP-Serviceabruf & Tages-Liegenschaft")
        if "akt_call" not in st.session_state or st.session_state["akt_call"] not in service_abrufe:
            st.session_state["akt_call"] = service_abrufe[0]

        c_cols = st.columns(min(len(service_abrufe), 2))
        for i_c, call_lbl in enumerate(service_abrufe):
            aktiv_c = (st.session_state["akt_call"] == call_lbl)
            if c_cols[i_c % 2].button(f"{'📋 ' if aktiv_c else '📁 '}{call_lbl}", key=f"call_btn_{i_c}", type="primary" if aktiv_c else "secondary", use_container_width=True):
                st.session_state["akt_call"] = call_lbl
                st.session_state.pop("akt_haus", None)
                st.session_state.pop("akt_ne", None)
                st.rerun()

        sel_call = st.session_state["akt_call"]
        df_l = df_plan[df_plan["sap_call_label"] == sel_call]
        akt_lieg_name = str(df_l["liegenschaft"].iloc[0] or "")

        haeuser = sorted([x for x in df_l["haus_bezeichnung"].dropna().unique() if str(x).strip()]) or ["Haus 1"]
        if "akt_haus" not in st.session_state or st.session_state["akt_haus"] not in haeuser:
            st.session_state["akt_haus"] = haeuser[0]

        st.markdown("### 2️⃣ Haus im Objekt")
        h_cols = st.columns(max(len(haeuser), 1))
        for i_h, haus in enumerate(haeuser):
            aktiv_h = (st.session_state["akt_haus"] == haus)
            if h_cols[i_h].button(f"{'✅ ' if aktiv_h else '🏘️ '}{haus}", key=f"haus_btn_{i_h}", type="primary" if aktiv_h else "secondary", use_container_width=True):
                st.session_state["akt_haus"] = haus
                st.session_state.pop("akt_ne", None)
                st.rerun()

        sel_haus = st.session_state["akt_haus"]
        df_h = df_l[df_l["haus_bezeichnung"].fillna("Haus 1") == sel_haus]

        ne_liste = sorted([x for x in df_h["nutzungseinheit"].dropna().unique() if str(x).strip()])
        st.markdown(f"### 3️⃣ Nutzereinheiten (NE) in **{sel_haus}** ({len(ne_liste)} Einheiten)")

        if not ne_liste:
            st.warning("Für dieses Haus sind noch keine Nutzereinheiten aus SAP hinterlegt.")
        else:
            if "akt_ne" not in st.session_state or st.session_state["akt_ne"] not in ne_liste:
                st.session_state["akt_ne"] = ne_liste[0]

            ne_cols = st.columns(2)
            for i_n, ne in enumerate(ne_liste):
                sub_ne = df_h[df_h["nutzungseinheit"] == ne]
                geschoss = str(sub_ne["geschoss_lage"].iloc[0] or "").strip()
                ges_eq = len(sub_ne)
                erl_eq = len(sub_ne[sub_ne["pruef_status"].astype(str).str.contains("Freigegeben|Büro|Fehltermin|Montiert", na=False)])
                ist_ft = sub_ne["pruef_status"].astype(str).str.contains("Fehltermin", na=False).any()
                ampel = "🟠" if ist_ft else ("🟢" if erl_eq == ges_eq else ("🟡" if erl_eq > 0 else "🔴"))
                aktiv_ne = (st.session_state["akt_ne"] == ne)
                lbl_ne = f"{ampel} {ne}" + (f" · {geschoss}" if geschoss else "") + f" ({erl_eq}/{ges_eq} Geräte)"
                if ne_cols[i_n % 2].button(lbl_ne, key=f"ne_btn_{i_n}", type="primary" if aktiv_ne else "secondary", use_container_width=True):
                    st.session_state["akt_ne"] = ne
                    st.rerun()

            sel_ne = st.session_state["akt_ne"]
            df_ne = df_h[df_h["nutzungseinheit"] == sel_ne]
            sel_geschoss = str(df_ne["geschoss_lage"].iloc[0] or "-")
            st.markdown("---")
            st.markdown(f"### 🏠 Nutzereinheit: **{sel_ne}** | Geschoss/Lage: **{sel_geschoss}**")

            if st.button("🚪 Fehltermin dokumentieren (Niemand angetroffen)", key=f"ft_btn_{sel_ne}", use_container_width=True):
                st.session_state[f"show_ft_{sel_ne}"] = not st.session_state.get(f"show_ft_{sel_ne}", False)

            if st.session_state.get(f"show_ft_{sel_ne}", False):
                klingel_foto = st.file_uploader("Foto vom Klingelschild / Türschild aufnehmen", type=["jpg", "jpeg", "png", "webp", "heic"], key=f"kl_{sel_call}_{sel_ne}")
                if klingel_foto and st.button("📸 Fehltermin mit Klingelschild-Foto speichern", type="primary", use_container_width=True):
                    with st.spinner("Prüfe Klingelschild..."):
                        k_res = agent_klingelschild_pruefung(foto_auf_max_kb(klingel_foto.getvalue(), 280))
                        if not k_res.ist_echtes_klingelschild:
                            st.error(f"Bitte direkt das Klingelschild fotografieren ({k_res.begruendung}).")
                        else:
                            zeit_jetzt = datetime.now().strftime("%d.%m.%Y %H:%M:%S")
                            for _, r_ft in df_ne.iterrows():
                                supabase.table("gescannte_heizkoerper_sap").update({
                                    "pruef_status": f"Fehltermin dokumentiert ({k_res.erkannter_name})",
                                    "erfasst_am": zeit_jetzt,
                                    "notiz": f"Fehltermin | Klingelschild: {k_res.erkannter_name}"
                                }).eq("id", int(r_ft["id"])).execute()
                            st.cache_data.clear()
                            st.session_state[f"show_ft_{sel_ne}"] = False
                            st.success(f"Fehltermin für {sel_ne} ({k_res.erkannter_name}) um {zeit_jetzt} gespeichert!")
                            st.rerun()

            gesamt_qm_ne = float(df_ne.drop_duplicates(subset=["raum_bezeichnung"])["raum_flaeche_qm"].fillna(0).sum())
            st.markdown(f"### 4️⃣ Gangfolge & SAP-Equipments (Erfasste Wohnfläche: **{format_de_zahl(gesamt_qm_ne, 1)} m²**)")
            offene_id_param = st.query_params.get("offen", "")

            for _, vorlage in df_ne.iterrows():
                eq_id = int(vorlage["id"])
                sap_eq_nr = str(vorlage.get("sap_equipment_id") or f"EQ-{eq_id}")
                sparte = str(vorlage.get("geraete_sparte") or "Heizkostenverteiler").strip()
                sp_kurz = SPARTE_KURZ.get(sparte, "[GERÄT]")
                raum = str(vorlage.get("raum_bezeichnung") or "Raum")
                ort = str(vorlage.get("montage_ort") or "-")
                raum_qm = float(vorlage.get("raum_flaeche_qm") or 0)
                status_aktuell = str(vorlage.get("pruef_status") or "Offen")
                ist_fertig = any(x in status_aktuell for x in ["Freigegeben", "Büro", "Montiert"])
                icon = "✅" if ist_fertig else "⏳"

                with st.expander(f"{icon} {raum} ({format_de_zahl(raum_qm, 1)} m²) · {sp_kurz} {sparte} ({sap_eq_nr}) | {status_aktuell}", expanded=(str(eq_id) == str(offene_id_param))):
                    st.query_params["offen"] = str(eq_id)
                    zeige_geraete_badge(sparte, sap_eq_nr, f"{raum} ({ort})")

                    st.markdown(f'<div class="recht-box"><b>📍 Verortung:</b> Liegenschaft: <b>{akt_lieg_name}</b> ➔ Haus: <b>{sel_haus}</b> ➔ NE: <b>{sel_ne}</b> ({sel_geschoss}) ➔ Raum: <b>{raum}</b> ({ort})</div>', unsafe_allow_html=True)

                    v_c1, v_c2 = st.columns(2)
                    raum_neu = v_c1.text_input("Raumbezeichnung (Verortung)", value=raum, key=f"rm_{eq_id}")
                    qm_neu = v_c2.number_input("Raumfläche (m²)", min_value=0.0, max_value=500.0, value=raum_qm, step=0.5, key=f"qm_{eq_id}")

                    if sparte == "Rauchwarnmelder" and qm_neu > 60.0:
                        st.warning("DIN-14676-Hinweis: Raumfläche liegt über 60 m² – bitte zweiten Rauchwarnmelder im Raum prüfen!")

                    scan_data = st.session_state.get(f"scan_res_{eq_id}")
                    hk_modus = "geschlossen"
                    vt_gruppe, vt_profil, vt_typ_man = "Plattenheizkörper", "Profiliert (mit Sicken)", str(vorlage.get("typ") or "Typ 22")
                    vt_h, vt_l = int(vorlage.get("bauhoehe_mm") or 600), int(vorlage.get("baulaenge_mm") or 1000)

                    if sparte == "Heizkostenverteiler":
                        vorgabe_typ = str(vorlage.get("typ") or "").strip()
                        hat_vorgabe = bool(vorgabe_typ and int(vorlage.get("bauhoehe_mm") or 0) > 0)

                        if hat_vorgabe:
                            st.info(
                                f"📋 **SAP Business One Vorgabe:** {vorgabe_typ} · "
                                f"{vorlage.get('bauhoehe_mm')}×{vorlage.get('baulaenge_mm')}×{vorlage.get('bautiefe_mm') or 100} mm · "
                                f"KQ: {format_de_zahl(vorlage.get('kq_wert'), 3)} · KC: {format_de_zahl(vorlage.get('kc_wert'), 2)}"
                            )
                            m_col1, m_col2 = st.columns(2)
                            if m_col1.button(
                                "✅ Vorhandene SAP-Daten übernehmen",
                                key=f"mod_ok_{eq_id}",
                                type="primary" if st.session_state.get(f"hk_mod_{eq_id}", "übernehmen") == "übernehmen" else "secondary",
                                use_container_width=True
                            ):
                                st.session_state[f"hk_mod_{eq_id}"] = "übernehmen"
                                st.rerun()
                            if m_col2.button(
                                "✏️ Abweichung / Bitte Daten neu eingeben",
                                key=f"mod_neu_{eq_id}",
                                type="primary" if st.session_state.get(f"hk_mod_{eq_id}", "übernehmen") == "eingabe" else "secondary",
                                use_container_width=True
                            ):
                                st.session_state[f"hk_mod_{eq_id}"] = "eingabe"
                                st.rerun()
                            hk_modus = st.session_state.get(f"hk_mod_{eq_id}", "übernehmen")
                        else:
                            st.warning("⚠️ Keine Heizkörper-Einträge aus SAP Business One vorhanden.")
                            if st.button(
                                "📝 Bitte Heizkörper-Daten eingeben" if not st.session_state.get(f"hk_offen_{eq_id}", False) else "🔼 Eingabemaske wieder schließen",
                                key=f"btn_open_hk_{eq_id}",
                                type="primary",
                                use_container_width=True
                            ):
                                st.session_state[f"hk_offen_{eq_id}"] = not st.session_state.get(f"hk_offen_{eq_id}", False)
                                st.rerun()
                            hk_modus = "eingabe" if st.session_state.get(f"hk_offen_{eq_id}", False) else "geschlossen"

                        if hk_modus == "eingabe":
                            st.markdown("**Heizkörper-Daten eingeben (VisualTherm DIN EN 442 & Foto-Erkennung):**")
                            vt1, vt2 = st.columns(2)
                            vt_gruppe = vt1.selectbox("Heizkörper-Gruppe", VISUALTHERM_GRUPPEN, key=f"vt_grp_{eq_id}")
                            vt_profil = vt2.selectbox("Formmerkmal", ["Profiliert (mit Sicken)", "Glatt / Plan", "Säulen / Glieder", "Rundrohre / Sprossen", "Lamellen / Konvektor"], key=f"vt_prof_{eq_id}")
                            vt3, vt4, vt5 = st.columns(3)
                            vt_typ_man = vt3.text_input("Typ / Glieder", value=vorgabe_typ or "Typ 22", key=f"vt_typ_{eq_id}")
                            vt_h = vt4.number_input("Höhe (mm)", min_value=100, max_value=3000, value=int(vorlage.get("bauhoehe_mm") or 600), step=50, key=f"vt_h_{eq_id}")
                            vt_l = vt5.number_input("Länge (mm)", min_value=200, max_value=4000, value=int(vorlage.get("baulaenge_mm") or 1000), step=50, key=f"vt_l_{eq_id}")

                            f_col1, f_col2 = st.columns(2)
                            hk_foto_1 = f_col1.file_uploader("📷 Heizkörper Foto 1", type=["jpg", "jpeg", "png", "webp", "heic"], key=f"hk_f1_{eq_id}")
                            hk_foto_2 = f_col2.file_uploader("📷 Heizkörper Foto 2", type=["jpg", "jpeg", "png", "webp", "heic"], key=f"hk_f2_{eq_id}")
                            if (hk_foto_1 or hk_foto_2) and st.button("🤖 Heizkörper-Erkennung starten", key=f"hk_btn_{eq_id}", type="primary", use_container_width=True):
                                with st.spinner("Analysiere Heizkörper (max. 280 KB)..."):
                                    try:
                                        opt_b = [foto_auf_max_kb(f.getvalue(), 280) for f in [hk_foto_1, hk_foto_2] if f]
                                        vis = agent_1_vision(opt_b)
                                        geo = agent_2_geometer(vis)
                                        kat = agent_3_katalog_pruefung(
                                            vis.heizkoerper_gruppe, vis.typ_erkannt,
                                            geo["bauhoehe_mm"], geo["berechnete_laenge_mm"], geo["bautiefe_mm"],
                                            vis.front_beschaffenheit, vis.anzahl_lagen, vis.anzahl_konvektoren,
                                            str(vorlage.get("hkv_hersteller") or "Engelmann")
                                        )
                                        st.session_state[f"scan_res_{eq_id}"] = {"vis": vis.model_dump(), "geo": geo, "kat": kat}
                                        scan_data = st.session_state[f"scan_res_{eq_id}"]
                                        st.success(f"Erkannt: **{vis.heizkoerper_gruppe} – {kat['typ']}** ({geo['bauhoehe_mm']}×{geo['berechnete_laenge_mm']} mm) | Match: **{kat['match_prozent']} %**")
                                    except Exception as ex:
                                        st.error(f"Fehler beim Foto-Scan: {ex}")

                            if scan_data:
                                kat = scan_data["kat"]
                                st.info(f"DIN EN 834: Pflicht-HKV: **{kat['anzahl_hkv_pflicht']}** | KQ: **{format_de_zahl(kat['kq_wert'], 4)}** | KC: **{format_de_zahl(kat['kc_wert_richtwert'], 3)}** | Höhe: **{kat['montage_hoehe_vorgabe']}**")

                    st.markdown(f"**Neues Gerät einscannen ({sparte} – SAP-Vorgabe & Pflicht-Scan):**")
                    sap_hersteller = str(vorlage.get("hkv_hersteller") or "Engelmann")
                    st.text_input(f"{sparte}-Hersteller (Vorgabe aus SAP Business One)", value=sap_hersteller, disabled=True, key=f"sap_hst_{eq_id}")

                    ger_foto = st.file_uploader(f"📷 {sparte}-Typenschild / Barcode fotografieren", type=["jpg", "jpeg", "png", "webp", "heic"], key=f"ger_up_{eq_id}")
                    if ger_foto and st.button(f"📟 {sparte}-Seriennummer jetzt aus Foto scannen", key=f"ger_btn_{eq_id}", use_container_width=True):
                        with st.spinner(f"Scanne {sparte}-Typenschild..."):
                            g_res = agent_universal_geraet_scan(foto_auf_max_kb(ger_foto.getvalue(), 280), sparte)
                            if not g_res.ist_gueltiges_geraet:
                                st.error(f"Falsches Objekt erkannt ({g_res.pruef_hinweis}) – Bitte direkt {sparte} fotografieren!")
                            elif not g_res.seriennummer:
                                st.error("Seriennummer nicht lesbar – bitte näher und schärfer fotografieren!")
                            else:
                                st.session_state[f"ger_sn_{eq_id}"] = g_res.seriennummer
                                st.session_state[f"ger_eich_{eq_id}"] = g_res.eichjahr_oder_norm
                                if g_res.zaehlerstand_aktuell:
                                    st.session_state[f"ger_st_neu_{eq_id}"] = g_res.zaehlerstand_aktuell
                                st.success(f"Gescannt: **{g_res.hersteller} {g_res.modell_bezeichnung}** | SN: **{g_res.seriennummer}** | Norm/Eichjahr: **{g_res.eichjahr_oder_norm}**")

                    gescannte_sn = st.session_state.get(f"ger_sn_{eq_id}", str(vorlage.get("hkv_seriennummer") or ""))
                    st.text_input(f"{sparte}-Seriennummer (Pflichtfeld – nur per Kamera-Scan befüllbar)", value=gescannte_sn, placeholder="Bitte oben Gerät fotografieren & scannen", disabled=True, key=f"sn_locked_{eq_id}")

                    st_alt_val = str(vorlage.get("zaehlerstand_alt") or "")
                    st_neu_val = st.session_state.get(f"ger_st_neu_{eq_id}", str(vorlage.get("zaehlerstand_neu") or "0,000"))
                    if sparte in ["Wasserzähler", "Wärmezähler"]:
                        z_c1, z_c2 = st.columns(2)
                        st_alt_val = z_c1.text_input("Zählerstand Altgerät (Ausbau)", value=st_alt_val, placeholder="z. B. 142,85", key=f"z_alt_{eq_id}")
                        st_neu_val = z_c2.text_input("Zählerstand Neugerät (Einbau)", value=st_neu_val, placeholder="z. B. 0,000", key=f"z_neu_{eq_id}")

                    st.markdown("**Monteur-Entscheidung & Baubehinderungsanzeige:**")
                    mc1, mc2 = st.columns(2)
                    if mc1.button("✅ Direkt tauschbar", key=f"t_ok_{eq_id}", use_container_width=True):
                        st.session_state[f"tausch_{eq_id}"] = "Direkt tauschbar"
                    if mc2.button("🚫 Verbaut / Nicht zugänglich", key=f"t_no_{eq_id}", use_container_width=True):
                        st.session_state[f"tausch_{eq_id}"] = "Verbaut / Nicht zugänglich"

                    tausch_akt = st.session_state.get(f"tausch_{eq_id}", "Direkt tauschbar")
                    st.caption(f"Aktuelle Bewertung: **{tausch_akt}**")

                    behinderung = st.selectbox("Baubehinderungsanzeige", ["✅ Nein – Alles in Ordnung", "⚠️ Ja – Baubehinderungsanzeige (Hindernis / nicht zugänglich)"], index=1 if "Verbaut" in tausch_akt else 0, key=f"beh_{eq_id}")
                    notiz_akt = st.text_input("Baustellen-Notiz", value=str(vorlage.get("notiz") or ""), placeholder="Optional: kurze Notiz...", key=f"notiz_{eq_id}")
                    norm_text = "DIN EN 834" if sparte == "Heizkostenverteiler" else ("DIN 14676" if sparte == "Rauchwarnmelder" else "MessEG / MessEV")
                    din_bestaetigt = st.checkbox(f"Ich bestätige die fachgerechte Montage, Verortung & Prüfung nach {norm_text}", value=True, key=f"din_{eq_id}")

                    if st.button("💾 Rechtssicher speichern & abschließen", key=f"save_{eq_id}", type="primary", use_container_width=True):
                        if not din_bestaetigt:
                            st.error(f"Bitte bestätige die Prüfung nach {norm_text}.")
                        elif sparte == "Heizkostenverteiler" and hk_modus == "geschlossen":
                            st.error("🚨 Pflichtfeld: Bitte zuerst auf 'Bitte Heizkörper-Daten eingeben' klicken und den Heizkörper erfassen!")
                        elif "Direkt tauschbar" in tausch_akt and not gescannte_sn.strip():
                            st.error(f"Pflichtfeld: Bitte zuerst die {sparte}-Seriennummer oben per Kamera einscannen!")
                        else:
                            zeit_jetzt = datetime.now().strftime("%d.%m.%Y %H:%M:%S")
                            beh_kurz = "BAUBEHINDERUNG" if "Ja" in behinderung else "OK"
                            update_daten = {
                                "raum_bezeichnung": raum_neu.strip(),
                                "raum_flaeche_qm": float(qm_neu),
                                "hkv_hersteller": sap_hersteller,
                                "hkv_seriennummer": gescannte_sn.strip(),
                                "zaehlerstand_alt": st_alt_val.strip(),
                                "zaehlerstand_neu": st_neu_val.strip(),
                                "eichjahr_baujahr": st.session_state.get(f"ger_eich_{eq_id}", str(vorlage.get("eichjahr_baujahr") or "")),
                                "notiz": f"[{tausch_akt} | {beh_kurz}] {notiz_akt}".strip(),
                                "erfasst_am": zeit_jetzt,
                            }
                            if sparte == "Heizkostenverteiler":
                                if scan_data:
                                    geo = scan_data["geo"]
                                    kat = scan_data["kat"]
                                    freigabe_ok = kat["match_prozent"] >= 90.0 and "Direkt tauschbar" in tausch_akt and "Nein" in behinderung
                                    update_daten.update({
                                        "typ": kat["typ"], "bauhoehe_mm": geo["bauhoehe_mm"], "baulaenge_mm": geo["berechnete_laenge_mm"],
                                        "bautiefe_mm": geo["bautiefe_mm"], "leistung_75_65_20": kat["leistung_75_65_20"],
                                        "leistung_55_45_20": kat["leistung_55_45_20"], "kq_wert": kat["kq_wert"],
                                        "kc_wert": kat["kc_wert_richtwert"], "kt_wert": kat["kt_wert_standard"],
                                        "k_ges_faktor": kat["k_ges_einheitsskala"], "anzahl_hkv": kat["anzahl_hkv_pflicht"],
                                        "pruef_status": f"Freigegeben ({kat['match_prozent']}%)" if freigabe_ok else f"Büro-Prüfung ({kat['match_prozent']}%)"
                                    })
                                else:
                                    prof_clean = "Glatt" if "Glatt" in vt_profil else "Profiliert"
                                    man_calc = agent_3_katalog_pruefung(vt_gruppe, vt_typ_man, int(vt_h), int(vt_l), 100, prof_clean, 2, 2, sap_hersteller)
                                    update_daten.update({
                                        "typ": vt_typ_man, "bauhoehe_mm": int(vt_h), "baulaenge_mm": int(vt_l),
                                        "leistung_75_65_20": man_calc["leistung_75_65_20"], "leistung_55_45_20": man_calc["leistung_55_45_20"],
                                        "kq_wert": man_calc["kq_wert"], "kc_wert": man_calc["kc_wert_richtwert"],
                                        "k_ges_faktor": man_calc["k_ges_einheitsskala"], "anzahl_hkv": man_calc["anzahl_hkv_pflicht"],
                                        "pruef_status": "Montiert / Erfasst (Vor Ort)" if ("Direkt tauschbar" in tausch_akt and "Nein" in behinderung) else "Büro-Prüfung (Baubehinderung)"
                                    })
                            else:
                                update_daten["pruef_status"] = "Montiert / Verortet" if ("Direkt tauschbar" in tausch_akt and "Nein" in behinderung) else "Büro-Prüfung (Baubehinderung)"

                            supabase.table("gescannte_heizkoerper_sap").update(update_daten).eq("id", eq_id).execute()
                            st.cache_data.clear()
                            st.success(f"{sparte} in '{raum_neu}' ({qm_neu} m²) um {zeit_jetzt} verortet & gespeichert!")
                            st.rerun()
with tab_buero:
    st.subheader("🖥️ Büro-Zentrale: SAP Business One Serviceabruf-Schnittstelle & Qualitätskontrolle")

    with st.expander("📥 SAP Business One Serviceabruf importieren (CSV-Schnittstelle)"):
        st.caption("Spalten: SAP_Serviceabruf;Liegenschaft;Haus;Nutzereinheit;Geschoss_Lage;Raum;Flaeche_qm;Montageort;Sparte;SAP_Equipment;Hersteller;Typ;Hoehe_mm;Laenge_mm")
        sap_csv = st.file_uploader("SAP Serviceabruf-Datei (.csv) hochladen", type=["csv"], key="sap_in_csv")
        if sap_csv and st.button("🚀 Serviceabruf aus SAP in Monteur-App einspielen", type="primary"):
            df_in = pd.read_csv(sap_csv, sep=";", encoding="utf-8-sig").fillna("")
            neu_cnt = 0
            for _, r_in in df_in.iterrows():
                supabase.table("gescannte_heizkoerper_sap").insert({
                    "erfassungs_herkunft": "SAP-SERVICEABRUF-IMPORT",
                    "sap_serviceabruf_id": str(r_in.get("SAP_Serviceabruf") or "SC-001"),
                    "liegenschaft": str(r_in.get("Liegenschaft") or ""),
                    "haus_bezeichnung": str(r_in.get("Haus") or "Haus 1"),
                    "nutzungseinheit": str(r_in.get("Nutzereinheit") or ""),
                    "geschoss_lage": str(r_in.get("Geschoss_Lage") or ""),
                    "raum_bezeichnung": str(r_in.get("Raum") or ""),
                    "raum_flaeche_qm": float(str(r_in.get("Flaeche_qm") or 0).replace(",", ".")),
                    "montage_ort": str(r_in.get("Montageort") or ""),
                    "geraete_sparte": str(r_in.get("Sparte") or "Heizkostenverteiler"),
                    "sap_equipment_id": str(r_in.get("SAP_Equipment") or ""),
                    "hkv_hersteller": str(r_in.get("Hersteller") or "Engelmann"),
                    "typ": str(r_in.get("Typ") or ""),
                    "bauhoehe_mm": int(float(r_in.get("Hoehe_mm") or 0)),
                    "baulaenge_mm": int(float(r_in.get("Laenge_mm") or 0)),
                    "pruef_status": "Offen (SAP-Serviceabruf)"
                }).execute()
                neu_cnt += 1
            st.cache_data.clear()
            st.success(f"{neu_cnt} SAP-Equipments erfolgreich eingespielt!")
            st.rerun()
    if df_alle.empty:
        st.info("Noch keine Datensätze vorhanden.")
    else:
        df_buero = df_alle[~df_alle["erfassungs_herkunft"].astype(str).str.contains("KATALOG-STAMMDATEN", na=False)].copy()
        filter_status = st.radio("Filter:", ["Alle Equipments", "⚠️ Nur Büro-Prüfung / Baubehinderung", "✅ Nur Fertige / Verortete"], horizontal=True)
        if "Büro-Prüfung" in filter_status:
            df_buero = df_buero[df_buero["pruef_status"].astype(str).str.contains("Büro-Prüfung", na=False)]
        elif "Fertige" in filter_status:
            df_buero = df_buero[df_buero["pruef_status"].astype(str).str.contains("Freigegeben|Montiert", na=False)]

        anzeige = pd.DataFrame({
            "ID": df_buero["id"], "SAP-Call": df_buero["sap_serviceabruf_id"], "Liegenschaft": df_buero["liegenschaft"],
            "Haus": df_buero["haus_bezeichnung"], "NE": df_buero["nutzungseinheit"], "Geschoss": df_buero["geschoss_lage"],
            "Raum": df_buero["raum_bezeichnung"], "m²": df_buero["raum_flaeche_qm"],
            "Sparte": df_buero["geraete_sparte"], "SAP-Eq": df_buero["sap_equipment_id"],
            "Hersteller & SN": df_buero["hkv_hersteller"].astype(str) + " | " + df_buero["hkv_seriennummer"].astype(str),
            "KQ": df_buero["kq_wert"].apply(lambda x: format_de_zahl(x, 3)),
            "KC": df_buero["kc_wert"].apply(lambda x: format_de_zahl(x, 2)),
            "Zählerstand": df_buero["zaehlerstand_neu"],
            "Status": df_buero["pruef_status"], "Erfasst am": df_buero["erfasst_am"], "Notiz": df_buero["notiz"]
        })
        st.dataframe(anzeige, use_container_width=True, hide_index=True)

        st.markdown("---")
        ex1, ex2 = st.columns(2)
        sap_sync_bytes = df_buero.to_csv(sep=";", index=False, encoding="utf-8-sig").encode("utf-8-sig")
        ex1.download_button("🔄 SAP Business One Rück-Synchronisation (CSV für Equipment-Stamm)", data=sap_sync_bytes, file_name=f"SAP_B1_Rueckmeldung_{datetime.now().strftime('%Y%m%d_%H%M')}.csv", mime="text/csv", use_container_width=True)
        lieg_name = str(df_buero["liegenschaft"].iloc[0]) if not df_buero.empty else "Gesamtbestand"
        pdf_bytes = erstelle_montage_pdf(df_buero, lieg_name)
        ex2.download_button("📄 Revisionssicheres Verortungs- & Montageprotokoll (PDF)", data=pdf_bytes, file_name=f"Objektus_Verortungsprotokoll_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf", mime="application/pdf", use_container_width=True)
