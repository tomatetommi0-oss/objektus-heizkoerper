import io
import json
import re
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
    agent_universal_geraet_scan, pruefe_seriennummer_streng, init_db
)

st.set_page_config(
    page_title="objektus | SAP Service & beren.io",
    page_icon="🔵",
    layout="wide",
    initial_sidebar_state="collapsed"
)

init_db()

st.markdown("""
<style>
    :root { color-scheme: light !important; }
    html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {
        background-color: #F4F7FB !important;
        color: #111827 !important;
    }
    h1, h2, h3, h4 { color: #183868 !important; font-family: 'Segoe UI', -apple-system, sans-serif; }
    p, span, label, div, small {
        color: #111827 !important;
        -webkit-text-fill-color: #111827 !important;
    }
    [data-testid="stExpander"], details {
        background-color: #FFFFFF !important;
        border: 1.5px solid #94A3B8 !important;
        border-left: 6px solid #183868 !important;
        border-radius: 10px !important;
        margin-bottom: 10px !important;
    }
    [data-testid="stExpander"] summary,
    [data-testid="stExpander"] summary *,
    details > summary,
    details > summary * {
        background-color: #FFFFFF !important;
        color: #183868 !important;
        -webkit-text-fill-color: #183868 !important;
        font-weight: 700 !important;
        font-size: 0.96rem !important;
        opacity: 1 !important;
    }
    .stButton > button {
        border-radius: 10px !important; font-weight: 700 !important; min-height: 48px !important;
        background-color: #FFFFFF !important; color: #183868 !important;
        -webkit-text-fill-color: #183868 !important;
        border: 1.5px solid #183868 !important;
    }
    .stButton > button * {
        color: #183868 !important;
        -webkit-text-fill-color: #183868 !important;
    }
    .stButton > button[kind="primary"] {
        background-color: #183868 !important; border-color: #183868 !important;
        color: #FFFFFF !important; -webkit-text-fill-color: #FFFFFF !important;
    }
    .stButton > button[kind="primary"] * {
        color: #FFFFFF !important; -webkit-text-fill-color: #FFFFFF !important;
    }
    input, select, textarea {
        color: #111827 !important; -webkit-text-fill-color: #111827 !important;
        background-color: #FFFFFF !important;
    }
    .fiori-header {
        background: linear-gradient(90deg, #183868 0%, #244E8E 100%) !important;
        color: #FFFFFF !important; padding: 12px 18px; border-radius: 12px; margin-bottom: 14px;
        display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px;
    }
    .fiori-header *, .fiori-header div {
        color: #FFFFFF !important; -webkit-text-fill-color: #FFFFFF !important;
    }
    .fiori-card {
        background: #FFFFFF !important; border-radius: 10px; padding: 12px 14px;
        border: 1px solid #CBD5E1; border-left: 5px solid #183868; margin-bottom: 10px;
    }
    .fiori-kpi {
        background: #FFFFFF !important; border-radius: 10px; padding: 10px; text-align: center; border: 1px solid #CBD5E1;
    }
    .recht-box {
        background-color: #EAF1FA !important; border-left: 4px solid #183868;
        padding: 9px 12px; border-radius: 6px; font-size: 0.9rem; margin: 8px 0;
    }
</style>
""", unsafe_allow_html=True)

        -webkit-text-fill-color: #183868 !important;
        border: 1.5px solid #183868 !important;
    }
    .stButton > button * {
        color: #183868 !important;
        -webkit-text-fill-color: #183868 !important;
    }
    .stButton > button[kind="primary"] {
        background-color: #183868 !important; border-color: #183868 !important;
        color: #FFFFFF !important; -webkit-text-fill-color: #FFFFFF !important;
    }
    .stButton > button[kind="primary"] * {
        color: #FFFFFF !important; -webkit-text-fill-color: #FFFFFF !important;
    }
    input, select, textarea {
        color: #111827 !important; -webkit-text-fill-color: #111827 !important;
        background-color: #FFFFFF !important;
    }
    .fiori-header {
        background: linear-gradient(90deg, #183868 0%, #244E8E 100%) !important;
        color: #FFFFFF !important; padding: 12px 18px; border-radius: 12px; margin-bottom: 14px;
        display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px;
    }
    .fiori-header *, .fiori-header div {
        color: #FFFFFF !important; -webkit-text-fill-color: #FFFFFF !important;
    }
    .fiori-card {
        background: #FFFFFF !important; border-radius: 10px; padding: 12px 14px;
        border: 1px solid #CBD5E1; border-left: 5px solid #183868; margin-bottom: 10px;
    }
    .fiori-kpi {
        background: #FFFFFF !important; border-radius: 10px; padding: 10px; text-align: center; border: 1px solid #CBD5E1;
    }
    .recht-box {
        background-color: #EAF1FA !important; border-left: 4px solid #183868;
        padding: 9px 12px; border-radius: 6px; font-size: 0.9rem; margin: 8px 0;
    }
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="fiori-header">
    <div style="background:#FFFFFF; padding:5px 13px; border-radius:8px; display:inline-flex; align-items:center;">
        <svg width="156" height="40" viewBox="0 0 210 56" fill="none">
            <defs>
                <linearGradient id="objArcGrad" x1="20" y1="6" x2="20" y2="50" gradientUnits="userSpaceOnUse">
                    <stop offset="0%" stop-color="#183868"/>
                    <stop offset="52%" stop-color="#274E8A"/>
                    <stop offset="100%" stop-color="#C0392B"/>
                </linearGradient>
            </defs>
            <path d="M 38 7 A 23 23 0 1 0 38 49" stroke="url(#objArcGrad)" stroke-width="3.6" stroke-linecap="round" fill="none"/>
            <path d="M 36 14 A 15 15 0 1 0 36 42" stroke="#2D7A7E" stroke-width="3.0" stroke-linecap="round" fill="none"/>
            <text x="27" y="36" fill="#183868" font-family="'Segoe UI', Arial, sans-serif" font-size="27" font-weight="700" letter-spacing="-0.5">objektus</text>
        </svg>
    </div>
    <div style="font-size:0.84rem; opacity:0.95;">SAP Business One Service · beren.io IoT · HKV · Wasser · Wärme · Rauchmelder</div>
</div>
""", unsafe_allow_html=True)
GERAETE_SVGS = {
    "Heizkostenverteiler": '<svg width="32" height="32" viewBox="0 0 36 36" fill="none"><rect x="9" y="3" width="18" height="30" rx="3" fill="#E2E8F0" stroke="#183868" stroke-width="2"/><rect x="12" y="7" width="12" height="7" rx="1" fill="#183868"/><text x="14" y="12.5" fill="#FFFFFF" font-size="5" font-family="monospace">HKV</text><circle cx="18" cy="21" r="2.2" fill="#183868"/></svg>',
    "Wasserzähler": '<svg width="32" height="32" viewBox="0 0 36 36" fill="none"><rect x="2" y="15" width="32" height="6" rx="1" fill="#94A3B8"/><circle cx="18" cy="18" r="11" fill="#E0F2FE" stroke="#0284C7" stroke-width="2.2"/><rect x="12" y="13" width="12" height="5" rx="1" fill="#FFFFFF" stroke="#0284C7" stroke-width="1"/></svg>',
    "Wärmezähler": '<svg width="32" height="32" viewBox="0 0 36 36" fill="none"><rect x="6" y="4" width="24" height="18" rx="3" fill="#FEF3C7" stroke="#D97706" stroke-width="2"/><rect x="10" y="8" width="16" height="6" rx="1" fill="#D97706"/><text x="12" y="13" fill="#FFFFFF" font-size="5" font-family="monospace">WMZ</text><path d="M12 22V31M24 22V31" stroke="#DC2626" stroke-width="2"/></svg>',
    "Rauchwarnmelder": '<svg width="32" height="32" viewBox="0 0 36 36" fill="none"><circle cx="18" cy="18" r="14" fill="#F8FAFC" stroke="#334155" stroke-width="2"/><circle cx="18" cy="18" r="9" fill="none" stroke="#94A3B8" stroke-width="1.5" stroke-dasharray="3 2"/><circle cx="18" cy="18" r="2.5" fill="#DC2626"/></svg>'
}

SPARTE_KURZ = {"Heizkostenverteiler": "[HKV]", "Wasserzähler": "[WZ]", "Wärmezähler": "[WMZ]", "Rauchwarnmelder": "[RWM]"}

def zeige_geraete_badge(sparte: str, sap_eq_nr: str, raum: str):
    svg = GERAETE_SVGS.get(sparte, GERAETE_SVGS["Heizkostenverteiler"])
    st.markdown(
        f'<div class="fiori-card" style="display:flex; align-items:center; gap:12px;">{svg}<div>'
        f'<div style="font-size:0.96rem; font-weight:700; color:#183868;">{sparte} · <span style="color:#556B82;">{sap_eq_nr}</span></div>'
        f'<div style="font-size:0.8rem; color:#556B82;">Einbauort: {raum}</div></div></div>',
        unsafe_allow_html=True
    )

def foto_eingabe_mobil(label: str, key_prefix: str):
    """Zeigt direkt den Kamera-Auslöser UND alternativ die Galerie-Auswahl nebeneinander."""
    c_cam, c_gal = st.columns(2)
    cam_bild = c_cam.camera_input(f"📸 {label} (Kamera)", key=f"cam_in_{key_prefix}")
    gal_bild = c_gal.file_uploader(f"🖼️ {label} (Galerie)", type=["jpg", "jpeg", "png"], key=f"file_in_{key_prefix}")
    return cam_bild if cam_bild is not None else gal_bild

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
        self.headers = {"apikey": key, "Authorization": f"Bearer {key}", "Content-Type": "application/json", "Prefer": "return=representation"}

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
    pdf.cell(0, 14, "objektus - SAP Serviceabruf & Verortungs-Protokoll (HKV / Wasser / Waerme / RWM)", ln=1, align="L")
    pdf.set_text_color(30, 30, 30)
    pdf.set_font("Helvetica", "", 9)
    pdf.ln(3)
    pdf.cell(0, 6, f"Auftrag / Liegenschaft: {titel_info} | Stand: {datetime.now().strftime('%d.%m.%Y %H:%M Uhr')} | Equipments: {len(df_protokoll)}", ln=1)
    pdf.ln(2)
    spalten = [("SAP-Call", 22), ("Wohnung (NE)", 34), ("Raum (m2)", 30), ("Sparte", 26), ("Herst. & SN", 48), ("Modell / Typ", 42), ("Stand / Faktor", 32), ("Status & Zeit", 43)]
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
    tab_monteur, tab_buero = st.tabs(["📱 Serviceabrufe (Monteur)", "🖥️ Büro-Zentrale & SAP / beren.io Sync"])

@st.cache_data(ttl=15)
def lade_daten():
    res = supabase.table("gescannte_heizkoerper_sap").select("*").order("id", desc=False).execute()
    return pd.DataFrame(res.data) if res.data else pd.DataFrame()

df_alle = lade_daten()
if not df_alle.empty:
    for sp in ["sap_serviceabruf_id", "sap_aktivitaet_id", "liegenschaft", "haus_bezeichnung", "nutzungseinheit", "geschoss_lage", "raum_bezeichnung", "montage_ort", "geraete_sparte", "hkv_seriennummer", "erfasst_am", "notiz", "sap_sync_status", "aes_key", "oms_code", "beren_telemetrie", "zaehlerstand_alt", "zaehlerstand_neu", "eichjahr_baujahr"]:
        if sp not in df_alle.columns:
            df_alle[sp] = ""
    if "raum_flaeche_qm" not in df_alle.columns:
        df_alle["raum_flaeche_qm"] = 0

with tab_monteur:
    if df_alle.empty:
        st.info("Noch keine SAP-Serviceabrufe eingespielt.")
    else:
        df_plan = df_alle[~df_alle["erfassungs_herkunft"].astype(str).str.contains("KATALOG-STAMMDATEN", na=False)].copy()
        df_plan = df_plan.drop_duplicates(subset=["liegenschaft", "nutzungseinheit", "sap_equipment_id"], keep="first").copy()
        df_plan["liegenschaft"] = df_plan["liegenschaft"].replace("", "Unbenannte Liegenschaft")
        df_plan["sap_serviceabruf_id"] = df_plan["sap_serviceabruf_id"].replace("", "SC-STANDARD")

        liegenschaften = sorted(df_plan["liegenschaft"].dropna().unique().tolist())
        if "akt_lieg" not in st.session_state or st.session_state["akt_lieg"] not in liegenschaften:
            ges_all = len(df_plan)
            erl_all = len(df_plan[df_plan["pruef_status"].astype(str).str.contains("Freigegeben|Büro|Fehltermin|Montiert", na=False)])
            k1, k2, k3 = st.columns(3)
            k1.markdown(f'<div class="fiori-kpi"><div style="font-size:1.3rem; font-weight:700; color:#183868;">{len(liegenschaften)}</div><div style="font-size:0.78rem; color:#556B82;">Tages-Liegenschaften</div></div>', unsafe_allow_html=True)
            k2.markdown(f'<div class="fiori-kpi"><div style="font-size:1.3rem; font-weight:700; color:#D97706;">{ges_all - erl_all}</div><div style="font-size:0.78rem; color:#556B82;">Offene Positionen</div></div>', unsafe_allow_html=True)
            k3.markdown(f'<div class="fiori-kpi"><div style="font-size:1.3rem; font-weight:700; color:#107E3E;">{erl_all}</div><div style="font-size:0.78rem; color:#556B82;">Erledigt</div></div>', unsafe_allow_html=True)

            st.markdown("#### 🏘️ 1. Tages-Liegenschaften (antippen zum Öffnen)")
            for i_l, lieg_lbl in enumerate(liegenschaften):
                sub_l = df_plan[df_plan["liegenschaft"] == lieg_lbl]
                anz_sc = sub_l["sap_serviceabruf_id"].nunique()
                anz_whg = sub_l["nutzungseinheit"].nunique()
                g_l = len(sub_l)
                e_l = len(sub_l[sub_l["pruef_status"].astype(str).str.contains("Freigegeben|Büro|Fehltermin|Montiert", na=False)])
                if st.button(f"🏘️ {lieg_lbl}\n{anz_sc} Serviceabruf(e) · {anz_whg} Wohnungen · {e_l}/{g_l} Geräte erledigt", key=f"open_lieg_{i_l}", use_container_width=True):
                    st.session_state["akt_lieg"] = lieg_lbl
                    st.session_state.pop("akt_call", None)
                    st.session_state.pop("akt_whg", None)
                    st.rerun()
        else:
            akt_lieg_name = st.session_state["akt_lieg"]
            df_l = df_plan[df_plan["liegenschaft"] == akt_lieg_name]
            service_abrufe = sorted(df_l["sap_serviceabruf_id"].unique().tolist())

            if "akt_call" not in st.session_state or st.session_state["akt_call"] not in service_abrufe:
                if st.button("⬅️ Zurück zu allen Tages-Liegenschaften", use_container_width=True):
                    st.session_state.pop("akt_lieg", None)
                    st.rerun()
                st.markdown(f"### 🏘️ {akt_lieg_name}")
                st.markdown("#### 📋 2. SAP-Serviceabrufe in dieser Liegenschaft")
                for i_c, sc_id in enumerate(service_abrufe):
                    sub_sc = df_l[df_l["sap_serviceabruf_id"] == sc_id]
                    anz_whg = sub_sc["nutzungseinheit"].nunique()
                    g_sc = len(sub_sc)
                    e_sc = len(sub_sc[sub_sc["pruef_status"].astype(str).str.contains("Freigegeben|Büro|Fehltermin|Montiert", na=False)])
                    if st.button(f"📋 Serviceabruf {sc_id}\n{anz_whg} Wohnungen (SAP-Aktivitäten) · {e_sc}/{g_sc} Geräte erledigt", key=f"open_sc_{i_c}", use_container_width=True):
                        st.session_state["akt_call"] = sc_id
                        st.session_state.pop("akt_whg", None)
                        st.rerun()
            else:
                sel_call = st.session_state["akt_call"]
                df_sc = df_l[df_l["sap_serviceabruf_id"] == sel_call]
                wohnungen = sorted([x for x in df_sc["nutzungseinheit"].dropna().unique() if str(x).strip()])

                if "akt_whg" not in st.session_state or st.session_state["akt_whg"] not in wohnungen:
                    if st.button(f"⬅️ Zurück zu Serviceabrufen ({akt_lieg_name})", use_container_width=True):
                        st.session_state.pop("akt_call", None)
                        st.rerun()
                    st.markdown(f"### 📋 Serviceabruf **{sel_call}** · {akt_lieg_name}")
                    st.markdown(f"#### 🚪 3. Wohnungen / SAP-Aktivitäten ({len(wohnungen)} Einheiten)")
                    for i_w, whg in enumerate(wohnungen):
                        sub_w = df_sc[df_sc["nutzungseinheit"] == whg]
                        haus_w = str(sub_w["haus_bezeichnung"].iloc[0] or "Haus 1")
                        gs_w = str(sub_w["geschoss_lage"].iloc[0] or "").strip()
                        akt_w = str(sub_w["sap_aktivitaet_id"].iloc[0] or "").strip()
                        g_w = len(sub_w)
                        e_w = len(sub_w[sub_w["pruef_status"].astype(str).str.contains("Freigegeben|Büro|Fehltermin|Montiert", na=False)])
                        ft_w = sub_w["pruef_status"].astype(str).str.contains("Fehltermin", na=False).any()
                        amp = "🟠" if ft_w else ("🟢" if e_w == g_w else ("🟡" if e_w > 0 else "🔴"))
                        lbl_w = f"{amp} {whg} ({haus_w}" + (f" · {gs_w}" if gs_w else "") + ")" + (f" · SAP-Akt: {akt_w}" if akt_w else "") + f" [{e_w}/{g_w}]"
                        if st.button(lbl_w, key=f"open_whg_{i_w}", use_container_width=True):
                            st.session_state["akt_whg"] = whg
                            st.rerun()
                else:
                    sel_ne = st.session_state["akt_whg"]
                    df_ne = df_sc[df_sc["nutzungseinheit"] == sel_ne]
                    sel_haus = str(df_ne["haus_bezeichnung"].iloc[0] or "Haus 1")
                    sel_geschoss = str(df_ne["geschoss_lage"].iloc[0] or "-")
                    sel_akt_id = str(df_ne["sap_aktivitaet_id"].iloc[0] or "").strip()
                    gesamt_qm_ne = float(df_ne.drop_duplicates(subset=["raum_bezeichnung"])["raum_flaeche_qm"].fillna(0).sum())

                    if st.button(f"⬅️ Zurück zu allen Wohnungen (Serviceabruf {sel_call})", use_container_width=True):
                        st.session_state.pop("akt_whg", None)
                        st.rerun()

                    st.markdown(f"### 🚪 {sel_ne} · {sel_haus} ({sel_geschoss})" + (f" · SAP-Aktivität: `{sel_akt_id}`" if sel_akt_id else ""))
                                        cl_key = f"checklisten_{sel_call}_{sel_ne}"
                    if cl_key not in st.session_state:
                        st.session_state[cl_key] = ["Standard-Checkliste (Gerätemontage & Verortung)"]

                    cl_c1, cl_c2 = st.columns([2, 1])
                    akt_checkliste = cl_c1.selectbox("📑 Aktive Checkliste in dieser Wohnung", st.session_state[cl_key], key=f"sel_cl_{sel_ne}")
                    with cl_c2:
                        if st.button("➕ Neue Checkliste anlegen", key=f"btn_new_cl_{sel_ne}", use_container_width=True):
                            st.session_state[f"show_cl_form_{sel_ne}"] = not st.session_state.get(f"show_cl_form_{sel_ne}", False)

                    if st.session_state.get(f"show_cl_form_{sel_ne}", False):
                        nc1, nc2 = st.columns([3, 1])
                        neue_cl_name = nc1.selectbox("Checklisten-Vorlage", ["Erstmontage-Checkliste (Neubau)", "Nachrüstung / Tausch-Checkliste", "Rauchwarnmelder-Wartung (DIN 14676)", "Sonderprüfung / Baubehinderung"], key=f"cl_tpl_{sel_ne}")
                        if nc2.button("✅ Öffnen", key=f"cl_add_ok_{sel_ne}", type="primary", use_container_width=True):
                            if neue_cl_name not in st.session_state[cl_key]:
                                st.session_state[cl_key].append(neue_cl_name)
                            st.session_state[f"show_cl_form_{sel_ne}"] = False
                            st.rerun()

                    sub_tab_check, sub_tab_ft, sub_tab_info = st.tabs([
                        f"🔧 {akt_checkliste} ({len(df_ne)} Positionen)",
                        "🚪 Fehltermin",
                        f"📐 Übersicht ({format_de_zahl(gesamt_qm_ne, 1)} m²)"
                    ])

                    with sub_tab_ft:
                        st.markdown(f"#### Fehltermin dokumentieren für **{sel_ne}** ({sel_geschoss})")
                        klingel_foto = foto_eingabe_mobil("Klingelschild / Türschild", f"kl_{sel_call}_{sel_ne}")
                        if klingel_foto and st.button("📸 Fehltermin jetzt speichern", type="primary", use_container_width=True):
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
                                            "sap_sync_status": "Bereit für SAP-Rücksync",
                                            "notiz": f"Fehltermin | Klingelschild: {k_res.erkannter_name}"
                                        }).eq("id", int(r_ft["id"])).execute()
                                    st.cache_data.clear()
                                    st.success(f"Fehltermin für {sel_ne} ({k_res.erkannter_name}) um {zeit_jetzt} gespeichert!")
                                    st.rerun()

                    with sub_tab_info:
                        st.metric("Gesamte erfasste Raumfläche", f"{format_de_zahl(gesamt_qm_ne, 1)} m²")
                        st.dataframe(df_ne[["raum_bezeichnung", "raum_flaeche_qm", "geraete_sparte", "sap_equipment_id", "hkv_hersteller", "hkv_seriennummer", "pruef_status"]], use_container_width=True, hide_index=True)

                    with sub_tab_check:
                        with st.expander("➕ Neuen Raum / Neues Gerät vor Ort anlegen (Erstmontage / Nachrüstung)"):
                            n_c1, n_c2, n_c3 = st.columns(3)
                            neu_sparte = n_c1.selectbox("Gerätesparte", ["Heizkostenverteiler", "Wasserzähler", "Wärmezähler", "Rauchwarnmelder"], key=f"new_sp_{sel_ne}")
                            neu_raum = n_c2.text_input("Raumbezeichnung", value="Wohnzimmer", key=f"new_rm_{sel_ne}")
                            neu_qm = n_c3.number_input("Raumfläche (m²)", min_value=0.0, max_value=500.0, value=20.0, step=0.5, key=f"new_qm_{sel_ne}")
                            n_c4, n_c5 = st.columns(2)
                            neu_ort = n_c4.text_input("Montageort", value="Unter Fenster", key=f"new_ort_{sel_ne}")
                            neu_hst = n_c5.selectbox("Hersteller", ["Engelmann", "Sontex", "Lorenz", "Wassergeräte", "Zenner", "Qundis", "Allmess", "Ei-Electronics", "Hager", "Hekatron", "Lupus", "FireAngel"], key=f"new_hst_{sel_ne}")
                            if st.button("✅ Raum & Gerät jetzt in Checkliste anlegen", key=f"btn_add_eq_{sel_ne}", type="primary", use_container_width=True):
                                eq_neu_id = f"VORORT-{datetime.now().strftime('%H%M%S')}"
                                supabase.table("gescannte_heizkoerper_sap").insert({
                                    "erfassungs_herkunft": "MONTEUR-ERSTAUSSTATTUNG",
                                    "sap_serviceabruf_id": sel_call,
                                    "sap_aktivitaet_id": sel_akt_id,
                                    "sap_equipment_id": eq_neu_id,
                                    "liegenschaft": akt_lieg_name,
                                    "haus_bezeichnung": sel_haus,
                                    "nutzungseinheit": sel_ne,
                                    "geschoss_lage": sel_geschoss,
                                    "raum_bezeichnung": neu_raum.strip(),
                                    "raum_flaeche_qm": float(neu_qm),
                                    "montage_ort": neu_ort.strip(),
                                    "geraete_sparte": neu_sparte,
                                    "hkv_hersteller": neu_hst,
                                    "pruef_status": "Offen (Erstausstattung - Bitte Daten eingeben)"
                                }).execute()
                                st.cache_data.clear()
                                st.success(f"{neu_sparte} in '{neu_raum}' angelegt!")
                                st.rerun()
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
                            icon = "✅" if ist_fertig else "🔧"

                            with st.expander(f"{icon} {raum} ({format_de_zahl(raum_qm, 1)} m²) · {sp_kurz} {sparte} | {status_aktuell}", expanded=(str(eq_id) == str(offene_id_param))):
                                st.query_params["offen"] = str(eq_id)
                                zeige_geraete_badge(sparte, sap_eq_nr, f"{raum} ({ort})")
                                st.markdown(f'<div class="recht-box"><b>📍 Verortung:</b> {akt_lieg_name} ➔ {sel_haus} ➔ {sel_ne} ({sel_geschoss}) ➔ {raum} ({ort})</div>', unsafe_allow_html=True)

                                v_c1, v_c2 = st.columns(2)
                                raum_neu = v_c1.text_input("Raumbezeichnung", value=raum, key=f"rm_{eq_id}")
                                qm_neu = v_c2.number_input("Raumfläche (m²)", min_value=0.0, max_value=500.0, value=raum_qm, step=0.5, key=f"qm_{eq_id}")
                                if sparte == "Rauchwarnmelder" and qm_neu > 60.0:
                                    st.warning("DIN-14676-Hinweis: Raumfläche > 60 m² – zweiten Rauchwarnmelder prüfen!")

                                scan_data = st.session_state.get(f"scan_res_{eq_id}")
                                hk_modus = "geschlossen"
                                vt_gruppe, vt_profil, vt_typ_man = "Plattenheizkörper", "Profiliert (mit Sicken)", str(vorlage.get("typ") or "")
                                vt_h, vt_l, vt_t = int(vorlage.get("bauhoehe_mm") or 600), int(vorlage.get("baulaenge_mm") or 1000), int(vorlage.get("bautiefe_mm") or 100)

                                if sparte == "Heizkostenverteiler":
                                    vorgabe_typ = str(vorlage.get("typ") or "").strip()
                                    hat_vorgabe = bool(vorgabe_typ and int(vorlage.get("bauhoehe_mm") or 0) > 0)

                                    if hat_vorgabe:
                                        st.info(f"📋 **SAP-Vorgabe:** {vorgabe_typ} · {vorlage.get('bauhoehe_mm')}×{vorlage.get('baulaenge_mm')}×{vorlage.get('bautiefe_mm') or 100} mm · KQ: {format_de_zahl(vorlage.get('kq_wert'), 3)} · KC: {format_de_zahl(vorlage.get('kc_wert'), 2)}")
                                        m_col1, m_col2 = st.columns(2)
                                        if m_col1.button("✅ Vorhandene SAP-Daten übernehmen", key=f"mod_ok_{eq_id}", type="primary" if st.session_state.get(f"hk_mod_{eq_id}", "übernehmen") == "übernehmen" else "secondary", use_container_width=True):
                                            st.session_state[f"hk_mod_{eq_id}"] = "übernehmen"
                                            st.rerun()
                                        if m_col2.button("✏️ Abweichung / Bitte Daten neu eingeben", key=f"mod_neu_{eq_id}", type="primary" if st.session_state.get(f"hk_mod_{eq_id}", "übernehmen") == "eingabe" else "secondary", use_container_width=True):
                                            st.session_state[f"hk_mod_{eq_id}"] = "eingabe"
                                            st.rerun()
                                        hk_modus = st.session_state.get(f"hk_mod_{eq_id}", "übernehmen")
                                    else:
                                        st.warning("⚠️ Keine Heizkörper-Einträge aus SAP Business One vorhanden.")
                                        if st.button("📝 Bitte Heizkörper-Daten eingeben" if not st.session_state.get(f"hk_offen_{eq_id}", False) else "🔼 Eingabemaske schließen", key=f"btn_open_hk_{eq_id}", type="primary", use_container_width=True):
                                            st.session_state[f"hk_offen_{eq_id}"] = not st.session_state.get(f"hk_offen_{eq_id}", False)
                                            st.rerun()
                                        hk_modus = "eingabe" if st.session_state.get(f"hk_offen_{eq_id}", False) else "geschlossen"

                                    if hk_modus == "eingabe":
                                        st.markdown("**1. VisualTherm-Bauart & Messwerte eingeben (Rippen / Stäbe / H×L×T):**")
                                        vt1, vt2 = st.columns(2)
                                        vt_gruppe = vt1.selectbox("Heizkörper-Gruppe (VisualTherm)", VISUALTHERM_GRUPPEN, key=f"vt_grp_{eq_id}")
                                        vt_profil = vt2.selectbox("Formmerkmal", ["Profiliert (mit Sicken)", "Glatt / Plan", "Säulen / Glieder", "Rundrohre / Sprossen", "Lamellen / Konvektor"], key=f"vt_prof_{eq_id}")

                                        if "Glieder" in vt_gruppe or "Röhren" in vt_gruppe:
                                            g_c1, g_c2, g_c3 = st.columns(3)
                                            vt_rippen = g_c1.number_input("Anzahl Glieder / Rippen", min_value=2, max_value=80, value=12, step=1, key=f"vt_rip_{eq_id}")
                                            vt_h = g_c2.number_input("Bauhöhe / Nabenabstand (mm)", min_value=150, max_value=2500, value=int(vorlage.get("bauhoehe_mm") or 600), step=50, key=f"vt_h_{eq_id}")
                                            vt_t = g_c3.number_input("Bautiefe / Säulen (mm)", min_value=60, max_value=300, value=160, step=10, key=f"vt_t_{eq_id}")
                                            vt_l = int(vt_rippen * 45)
                                            vt_typ_man = f"{vt_gruppe} ({vt_rippen} Glieder)"
                                            mass_info = f"{vt_gruppe}, {vt_rippen} Glieder/Rippen, Höhe {vt_h} mm, Tiefe {vt_t} mm"
                                        elif "Badheizkörper" in vt_gruppe:
                                            b_c1, b_c2, b_c3 = st.columns(3)
                                            vt_staebe = b_c1.number_input("Anzahl Stäbe / Sprossen", min_value=4, max_value=60, value=20, step=1, key=f"vt_stb_{eq_id}")
                                            vt_h = b_c2.number_input("Bauhöhe (mm)", min_value=400, max_value=2500, value=int(vorlage.get("bauhoehe_mm") or 1200), step=50, key=f"vt_h_{eq_id}")
                                            vt_l = b_c3.number_input("Baubreite (mm)", min_value=300, max_value=1200, value=int(vorlage.get("baulaenge_mm") or 600), step=50, key=f"vt_l_{eq_id}")
vt_t = 35
vt_typ_man = f"Badheizkörper ({vt_staebe} Stäbe)"
mass_info = f"Badheizkörper, {vt_staebe} Stäbe/Sprossen, Höhe {vt_h} mm, Breite {vt_l} mm"
else:
p_c1, p_c2, p_c3 = st.columns(3)
vt_h = p_c1.number_input("Bauhöhe (mm)", min_value=100, max_value=3000, value=int(vorlage.get("bauhoehe_mm") or 600), step=50, key=f"vt_h_{eq_id}")
vt_l = p_c2.number_input("Baulänge (mm)", min_value=200, max_value=4000, value=int(vorlage.get("baulaenge_mm") or 1000), step=50, key=f"vt_l_{eq_id}")
vt_t = p_c3.number_input("Bautiefe (mm)", min_value=30, max_value=300, value=int(vorlage.get("bautiefe_mm") or 100), step=5, key=f"vt_t_{eq_id}")
vt_typ_man = st.text_input("Typ (wird durch Foto-Scan präzisiert)", value=vorgabe_typ, placeholder="z. B. Typ 11 / Typ 22 / Typ 33", key=f"vt_typ_{eq_id}")
mass_info = f"{vt_gruppe}, Höhe {vt_h} mm, Länge {vt_l} mm, Tiefe {vt_t} mm"
st.markdown("2. Foto aufnehmen (KI bestimmt Bauart & gleicht mit 6.619er-DB ab):")
hk_foto_1 = foto_eingabe_mobil("Heizkörper Foto 1 (Frontal)", f"hk1_{eq_id}")
hk_foto_2 = foto_eingabe_mobil("Heizkörper Foto 2 (Seite / Tiefe)", f"hk2_{eq_id}")
if (hk_foto_1 or hk_foto_2) and st.button("🤖 Mit Messwerten & Foto in 6.619er-DB bestimmen", key=f"hk_btn_{eq_id}", type="primary", use_container_width=True):
with st.spinner("Bestimme Heizkörper & prüfe 6.619er-Datenbank..."):
try:
opt_b = [foto_auf_max_kb(f.getvalue(), 280) for f in [hk_foto_1, hk_foto_2] if f]
vis = agent_1_vision(opt_b, mass_info)
kat = agent_3_katalog_pruefung(
vt_gruppe, vis.typ_erkannt,
int(vt_h), int(vt_l), int(vt_t),
vis.front_beschaffenheit, vis.anzahl_lagen, vis.anzahl_konvektoren,
str(vorlage.get("hkv_hersteller") or "Engelmann")
)
st.session_state[f"scan_res_{eq_id}"] = {
"vis": vis.model_dump(),
"geo": {"bauhoehe_mm": int(vt_h), "berechnete_laenge_mm": int(vt_l), "bautiefe_mm": int(vt_t)},
"kat": kat
}
scan_data = st.session_state[f"scan_res_{eq_id}"]
st.success(f"✅ {kat.get('katalog_quelle')}: {kat['typ']} ({vt_h}×{vt_l}×{vt_t} mm) | {kat['leistung_75_65_20']} W | Match: {kat['match_prozent']} %")
except Exception as ex:
st.error(f"Hinweis: {ex}")
if scan_data:
kat = scan_data["kat"]
st.info(f"DIN EN 834: Pflicht-HKV: {kat['anzahl_hkv_pflicht']} | KQ: {format_de_zahl(kat['kq_wert'], 4)} | KC: {format_de_zahl(kat['kc_wert_richtwert'], 3)} | Höhe: {kat['montage_hoehe_vorgabe']}")
st.markdown(f"**Neues Gerät einscannen ({sparte} – DIN EN 13757 / Scan-Matrix):**")
                                sap_hersteller = str(vorlage.get("hkv_hersteller") or "Engelmann")
                                st.text_input(f"{sparte}-Hersteller (Vorgabe)", value=sap_hersteller, disabled=True, key=f"sap_hst_{eq_id}")

                                sechser_ausnahme = st.checkbox("Sonderregel: 6-Zeichen-Kennung (Ziffern + Buchstaben erlaubt, sonst streng 8 Ziffern)", key=f"reg6_{eq_id}")
                                ger_foto = foto_eingabe_mobil(f"{sparte} DataMatrix / QR / Barcode", f"ger_{eq_id}")

                                if ger_foto is not None:
                                    foto_hash = hash(ger_foto.getvalue())
                                    if st.session_state.get(f"last_scan_hash_{eq_id}") != foto_hash:
                                        with st.spinner(f"Übersetze {sparte}-Scan-Matrix automatisch..."):
                                            g_res = agent_universal_geraet_scan(foto_auf_max_kb(ger_foto.getvalue(), 280), sparte)
                                            st.session_state[f"last_scan_hash_{eq_id}"] = foto_hash
                                            if not g_res.ist_gueltiges_geraet:
                                                st.error(f"Falsches Objekt erkannt ({g_res.pruef_hinweis}) – Bitte direkt {sparte} fotografieren!")
                                            else:
                                                st.session_state[f"ger_roh_{eq_id}"] = g_res.roh_matrix_text
                                                st.session_state[f"ger_sn_{eq_id}"] = g_res.seriennummer
                                                st.session_state[f"ger_eich_{eq_id}"] = g_res.eichjahr_oder_norm
                                                if g_res.aes_key_erkannt:
                                                    st.session_state[f"ger_aes_{eq_id}"] = g_res.aes_key_erkannt
                                                if g_res.zaehlerstand_aktuell:
                                                    st.session_state[f"ger_st_neu_{eq_id}"] = g_res.zaehlerstand_aktuell

                                gescannte_sn = st.session_state.get(f"ger_sn_{eq_id}", str(vorlage.get("hkv_seriennummer") or ""))
                                if gescannte_sn:
                                    _clean = re.sub(r"[^A-Z0-9]", "", gescannte_sn.upper())
                                    if sechser_ausnahme and len(_clean) >= 6:
                                        gescannte_sn = _clean[-6:]
                                    elif not sechser_ausnahme:
                                        _ziff = re.findall(r"\d{8}", _clean)
                                        if _ziff:
                                            gescannte_sn = _ziff[-1]

                                sn_ok, sn_msg = pruefe_seriennummer_streng(gescannte_sn, sechser_ausnahme)
                                if gescannte_sn:
                                    if sn_ok:
                                        st.success(f"✅ {sn_msg}" + (f" | Matrix-Rohdaten: `{st.session_state.get(f'ger_roh_{eq_id}')}`" if st.session_state.get(f'ger_roh_{eq_id}') else ""))
                                    else:
                                        st.error(f"🚨 {sn_msg}")

                                st.text_input(f"{sparte}-Seriennummer (geprüft)", value=gescannte_sn, placeholder="Bitte oben Gerät fotografieren", disabled=True, key=f"sn_locked_{eq_id}")
                                aes_key_val = st.text_input("AES-128-Schlüssel für beren.io (32 Zeichen Hex)", value=st.session_state.get(f"ger_aes_{eq_id}", str(vorlage.get("aes_key") or "")), max_chars=32, key=f"aes_{eq_id}")

                                st_alt_val = str(vorlage.get("zaehlerstand_alt") or "")
                                st_neu_val = st.session_state.get(f"ger_st_neu_{eq_id}", str(vorlage.get("zaehlerstand_neu") or "0,000"))
                                if sparte in ["Wasserzähler", "Wärmezähler"]:
                                    z_c1, z_c2 = st.columns(2)
                                    st_alt_val = z_c1.text_input("Zählerstand Altgerät", value=st_alt_val, placeholder="z. B. 142,85", key=f"z_alt_{eq_id}")
                                    st_neu_val = z_c2.text_input("Zählerstand Neugerät", value=st_neu_val, placeholder="z. B. 0,000", key=f"z_neu_{eq_id}")

                                mc1, mc2 = st.columns(2)
                                if mc1.button("✅ Direkt tauschbar", key=f"t_ok_{eq_id}", use_container_width=True):
                                    st.session_state[f"tausch_{eq_id}"] = "Direkt tauschbar"
                                if mc2.button("🚫 Verbaut / Nicht zugänglich", key=f"t_no_{eq_id}", use_container_width=True):
                                    st.session_state[f"tausch_{eq_id}"] = "Verbaut / Nicht zugänglich"
                                tausch_akt = st.session_state.get(f"tausch_{eq_id}", "Direkt tauschbar")
                                behinderung = st.selectbox("Baubehinderungsanzeige", ["✅ Nein – Alles in Ordnung", "⚠️ Ja – Baubehinderungsanzeige (Hindernis / nicht zugänglich)"], index=1 if "Verbaut" in tausch_akt else 0, key=f"beh_{eq_id}")
                                notiz_akt = st.text_input("Baustellen-Notiz", value=str(vorlage.get("notiz") or ""), key=f"notiz_{eq_id}")
                                norm_text = "DIN EN 834" if sparte == "Heizkostenverteiler" else ("DIN 14676" if sparte == "Rauchwarnmelder" else "DIN EN 13757 / MessEG")
                                din_bestaetigt = st.checkbox(f"Fachgerechte Montage & Verortung nach {norm_text} bestätigt", value=True, key=f"din_{eq_id}")

                                if st.button("💾 Rechtssicher speichern & abschließen", key=f"save_{eq_id}", type="primary", use_container_width=True):
                                    if not din_bestaetigt:
                                        st.error(f"Bitte Prüfung nach {norm_text} bestätigen.")
                                    elif sparte == "Heizkostenverteiler" and hk_modus == "geschlossen":
                                        st.error("Bitte zuerst auf 'Bitte Heizkörper-Daten eingeben' klicken!")
                                    elif "Direkt tauschbar" in tausch_akt and not sn_ok:
                                        st.error(f"Speichern gesperrt: {sn_msg}")
                                    else:
                                        zeit_jetzt = datetime.now().strftime("%d.%m.%Y %H:%M:%S")
                                        beh_kurz = "BAUBEHINDERUNG" if "Ja" in behinderung else "OK"
                                        update_daten = {
                                            "raum_bezeichnung": raum_neu.strip(), "raum_flaeche_qm": float(qm_neu),
                                            "hkv_hersteller": sap_hersteller, "hkv_seriennummer": gescannte_sn.strip(),
                                            "aes_key": aes_key_val.strip().upper(),
                                            "zaehlerstand_alt": st_alt_val.strip(), "zaehlerstand_neu": st_neu_val.strip(),
                                            "eichjahr_baujahr": st.session_state.get(f"ger_eich_{eq_id}", str(vorlage.get("eichjahr_baujahr") or "")),
                                            "notiz": f"[{tausch_akt} | {beh_kurz}] {notiz_akt}".strip(),
                                            "erfasst_am": zeit_jetzt, "sap_sync_status": "Bereit für SAP-Rücksync",
                                        }
                                        if sparte == "Heizkostenverteiler":
                                            if hk_modus == "übernehmen":
                                                update_daten["pruef_status"] = "Freigegeben (Bestand übernommen)" if ("Direkt tauschbar" in tausch_akt and "Nein" in behinderung) else "Büro-Prüfung (Baubehinderung)"
                                            elif scan_data:
                                                geo, kat = scan_data["geo"], scan_data["kat"]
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
                                                man_calc = agent_3_katalog_pruefung(vt_gruppe, vt_typ_man or "Typ 22", int(vt_h), int(vt_l), int(vt_t), prof_clean, 2, 2, sap_hersteller)
                                                update_daten.update({
"typ": vt_typ_man or "Typ 22", "bauhoehe_mm": int(vt_h), "baulaenge_mm": int(vt_l), "bautiefe_mm": int(vt_t),
"leistung_75_65_20": man_calc["leistung_75_65_20"], "leistung_55_45_20": man_calc["leistung_55_45_20"],
"kq_wert": man_calc["kq_wert"], "kc_wert": man_calc["kc_wert_richtwert"],
"k_ges_faktor": man_calc["k_ges_einheitsskala"], "anzahl_hkv": man_calc["anzahl_hkv_pflicht"],
"pruef_status": "Montiert / Erfasst (Vor Ort)" if ("Direkt tauschbar" in tausch_akt and "Nein" in behinderung) else "Büro-Prüfung (Baubehinderung)"
})
else:
update_daten["pruef_status"] = "Montiert / Verortet" if ("Direkt tauschbar" in tausch_akt and "Nein" in behinderung) else "Büro-Prüfung (Baubehinderung)"
supabase.table("gescannte_heizkoerper_sap").update(update_daten).eq("id", eq_id).execute()
st.cache_data.clear()
st.success(f"{sparte} in '{raum_neu}' rechtssicher gespeichert!")
st.rerun()
python
with tab_buero:
st.subheader("🖥️ Büro-Zentrale: SAP Business One & beren.io IoT-Cloud Synchronisation")
sync_c1, sync_c2 = st.columns(2)
with sync_c1:
st.markdown("### 📥 1. SAP Business One Hin-Sync (OSCL / OCLG / OINS)")
sap_schema = st.radio(
"SAP Zuordnungs-Modell:",
["🔧 Custom: SAP-Aktivitäten (OCLG) = Wohnungen (FSM4)", "🏢 Standard: SAP Serviceabruf -> Equipment"],
horizontal=True
)
sap_csv = st.file_uploader("SAP Business One Export (.csv) einlesen", type=["csv"], key="sap_in_csv")
if sap_csv and st.button("🔄 Hin-Sync aus SAP abgleichen", type="primary", use_container_width=True):
df_in = pd.read_csv(sap_csv, sep=";", encoding="utf-8-sig").fillna("")
df_in = df_in.drop_duplicates(subset=["SAP_Serviceabruf", "SAP_Equipment"], keep="last")
bestand = supabase.table("gescannte_heizkoerper_sap").select("id,sap_serviceabruf_id,sap_equipment_id,pruef_status").execute().data or []
vorhanden_map = {(str(b.get("sap_serviceabruf_id") or "").strip(), str(b.get("sap_equipment_id") or "").strip()): b for b in bestand}
neu_cnt, upd_cnt, schutz_cnt = 0, 0, 0
for _, r_in in df_in.iterrows():
call_id = str(r_in.get("SAP_Serviceabruf") or "SC-001").strip()
eq_code = str(r_in.get("SAP_Equipment") or "").strip()
datensatz = {
"erfassungs_herkunft": "SAP-B1-BIDIREKTIONAL-SYNC",
"sap_serviceabruf_id": call_id,
"sap_aktivitaet_id": str(r_in.get("SAP_Aktivitaet_ID") or r_in.get("ClgCode") or "").strip(),
"liegenschaft": str(r_in.get("Liegenschaft") or "").strip(),
"haus_bezeichnung": str(r_in.get("Haus") or "Haus 1").strip(),
"nutzungseinheit": str(r_in.get("Nutzereinheit") or "").strip(),
"geschoss_lage": str(r_in.get("Geschoss_Lage") or "").strip(),
"raum_bezeichnung": str(r_in.get("Raum") or "").strip(),
"raum_flaeche_qm": float(str(r_in.get("Flaeche_qm") or 0).replace(",", ".")),
"montage_ort": str(r_in.get("Montageort") or "").strip(),
"geraete_sparte": str(r_in.get("Sparte") or "Heizkostenverteiler").strip(),
"sap_equipment_id": eq_code,
"hkv_hersteller": str(r_in.get("Hersteller") or "Engelmann").strip(),
"typ": str(r_in.get("Typ") or "").strip(),
"bauhoehe_mm": int(float(r_in.get("Hoehe_mm") or 0)),
"baulaenge_mm": int(float(r_in.get("Laenge_mm") or 0)),
}
if (call_id, eq_code) in vorhanden_map:
alt_row = vorhanden_map[(call_id, eq_code)]
if any(x in str(alt_row.get("pruef_status") or "") for x in ["Freigegeben", "Montiert", "Fehltermin"]):
schutz_cnt += 1
else:
supabase.table("gescannte_heizkoerper_sap").update(datensatz).eq("id", int(alt_row["id"])).execute()
upd_cnt += 1
else:
datensatz["pruef_status"] = "Offen (SAP-Serviceabruf)"
datensatz["sap_sync_status"] = "Von SAP empfangen"
supabase.table("gescannte_heizkoerper_sap").insert(datensatz).execute()
neu_cnt += 1
st.cache_data.clear()
st.success(f"Hin-Sync: {neu_cnt} neu, {upd_cnt} aktualisiert, {schutz_cnt} erledigte geschützt!")
st.rerun()
with sync_c2:
st.markdown("### 📤 2. SAP Business One Rück-Sync")
if not df_alle.empty:
df_plan_all = df_alle[~df_alle["erfassungs_herkunft"].astype(str).str.contains("KATALOG-STAMMDATEN", na=False)].copy()
df_bereit = df_plan_all[df_plan_all["pruef_status"].astype(str).str.contains("Freigegeben|Montiert|Fehltermin|Büro-Prüfung", na=False)].copy()
df_ungesynct = df_bereit[~df_bereit["sap_sync_status"].astype(str).str.contains("Synchronisiert", na=False)].copy()
export_df = df_ungesynct if not df_ungesynct.empty else df_bereit
st.download_button(
"📤 SAP B1 Equipment- & Zähler-Rückmeldung (CSV)",
data=export_df.to_csv(sep=";", index=False, encoding="utf-8-sig").encode("utf-8-sig"),
file_name=f"SAP_B1_Equipments_RueckSync_{datetime.now().strftime('%Y%m%d_%H%M')}.csv",
mime="text/csv", type="primary", use_container_width=True
)
if not export_df.empty:
akt_rows = []
for (sc, whg), grp in export_df.groupby(["sap_serviceabruf_id", "nutzungseinheit"]):
ist_ft = grp["pruef_status"].astype(str).str.contains("Fehltermin", na=False).any()
akt_rows.append({
"SAP_Serviceabruf": sc,
"SAP_Aktivitaet_ID": str(grp["sap_aktivitaet_id"].iloc[0] or ""),
"Wohnung_NE": whg,
"SAP_Aktivitaet_Status": "Wiedervorlage (Fehltermin)" if ist_ft else "Geschlossen (Erledigt)",
"Bearbeitete_Geraete": len(grp)
})
st.download_button(
"🏠 SAP B1 Aktivitäten-Status / Wohnungen (OCLG CSV)",
data=pd.DataFrame(akt_rows).to_csv(sep=";", index=False, encoding="utf-8-sig").encode("utf-8-sig"),
file_name=f"SAP_B1_Aktivitaeten_Wohnungen_{datetime.now().strftime('%Y%m%d_%H%M')}.csv",
mime="text/csv", use_container_width=True
)
st.markdown("---")
st.subheader("🌐 beren.io IoT-Cloud & 4G/5G-Gateway (wM-Bus / OMS / LoRaWAN / DIN 14676)")
b_c1, b_c2 = st.columns(2)
with b_c1:
st.markdown("#### 📤 Geräte & AES-128-Schlüssel an beren.io senden")
if not df_alle.empty:
df_iot = df_alle[~df_alle["erfassungs_herkunft"].astype(str).str.contains("KATALOG-STAMMDATEN", na=False)].copy()
df_iot = df_iot[df_iot["hkv_seriennummer"].astype(str).str.strip() != ""]
if not df_iot.empty:
oms_map = {"Engelmann": "EFE", "Sontex": "SON", "Lorenz": "LOR", "Wassergeräte": "WAG", "Zenner": "ZRI", "Ei-Electronics": "EIE", "Hager": "HAG", "Qundis": "QDS", "Allmess": "ALM", "Hekatron": "HEK", "Lupus": "LUP"}
beren_export = pd.DataFrame({
"device_eui_serial": df_iot["hkv_seriennummer"],
"manufacturer_oms": df_iot["hkv_hersteller"].map(lambda x: oms_map.get(str(x), "OMS")),
"device_type": df_iot["geraete_sparte"],
"aes_128_key": df_iot["aes_key"],
"location_building": df_iot["liegenschaft"],
"unit_apartment": df_iot["nutzungseinheit"],
"room": df_iot["raum_bezeichnung"]
})
st.download_button(
"📥 beren.io Provisionierungs-CSV (für Webdyn-4G/5G-Gateway)",
data=beren_export.to_csv(sep=";", index=False, encoding="utf-8-sig").encode("utf-8-sig"),
file_name=f"beren_io_provision_{datetime.now().strftime('%Y%m%d_%H%M')}.csv",
mime="text/csv", type="primary", use_container_width=True
)
with b_c2:
st.markdown("#### 📥 Gateway-Telemetrie & DIN 14676 aus beren.io holen")
beren_in = st.file_uploader("beren.io Telemetrie-Export (.csv) einlesen", type=["csv"], key="beren_in_csv")
if beren_in and st.button("🔄 beren.io Messwerte & DIN-14676-Status abgleichen", type="primary", use_container_width=True):
df_b_in = pd.read_csv(beren_in, sep=";", encoding="utf-8-sig").fillna("")
akt_cnt = 0
for _, rb in df_b_in.iterrows():
sn_b = str(rb.get("device_eui_serial") or rb.get("Seriennummer") or "").strip()
stand_b = str(rb.get("zaehlerstand") or rb.get("value") or "").strip()
din_ok = str(rb.get("din_14676_status") or "OK - DIN 14676 bestanden").strip()
if sn_b:
treffer = supabase.table("gescannte_heizkoerper_sap").select("id").eq("hkv_seriennummer", sn_b).execute().data or []
for tr in treffer:
upd_b = {"beren_telemetrie": f"{din_ok} ({datetime.now().strftime('%d.%m.%Y %H:%M')})"}
if stand_b:
upd_b["zaehlerstand_neu"] = stand_b
supabase.table("gescannte_heizkoerper_sap").update(upd_b).eq("id", int(tr["id"])).execute()
akt_cnt += 1
st.cache_data.clear()
st.success(f"{akt_cnt} Geräte mit beren.io-Gateway-Daten aktualisiert!")
st.rerun()
st.markdown("---")
if not df_alle.empty:
df_buero = df_alle[~df_alle["erfassungs_herkunft"].astype(str).str.contains("KATALOG-STAMMDATEN", na=False)].copy()
anzeige = pd.DataFrame({
"ID": df_buero["id"], "SAP-Call": df_buero["sap_serviceabruf_id"], "SAP-Akt (Whg)": df_buero["sap_aktivitaet_id"],
"Liegenschaft": df_buero["liegenschaft"], "NE": df_buero["nutzungseinheit"], "Raum": df_buero["raum_bezeichnung"],
"Sparte": df_buero["geraete_sparte"], "Herst. & SN": df_buero["hkv_hersteller"].astype(str) + " | " + df_buero["hkv_seriennummer"].astype(str),
"AES-Key": df_buero["aes_key"], "beren.io": df_buero["beren_telemetrie"],
"Status": df_buero["pruef_status"], "SAP-Sync": df_buero["sap_sync_status"]
})
st.dataframe(anzeige, use_container_width=True, hide_index=True)
lieg_name = str(df_buero["liegenschaft"].iloc[0]) if not df_buero.empty else "Gesamtbestand"
st.download_button("📄 Revisionssicheres Verortungs- & Montageprotokoll (PDF)", data=erstelle_montage_pdf(df_buero, lieg_name), file_name=f"Objektus_Verortungsprotokoll_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf", mime="application/pdf", use_container_width=True)






