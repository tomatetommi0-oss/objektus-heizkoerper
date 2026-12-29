import io, json, re, urllib.parse, urllib.request
from datetime import datetime
import pandas as pd
import streamlit as st
from fpdf import FPDF
from PIL import Image
from ki_motor import (
    agent_1_vision, agent_2_geometer, agent_3_katalog_pruefung,
    agent_klingelschild_pruefung, agent_universal_geraet_scan,
    pruefe_seriennummer_streng, init_db
)

st.set_page_config(page_title="objektus | SAP Service & beren.io", page_icon="🔵", layout="wide", initial_sidebar_state="collapsed")
init_db()

st.markdown("""<style>
:root { color-scheme: light !important; }
html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"] { background-color: #F4F7FB !important; color: #111827 !important; }
h1, h2, h3, h4 { color: #183868 !important; font-family: 'Segoe UI', sans-serif; }
p, span, label, div, small { color: #111827 !important; -webkit-text-fill-color: #111827 !important; }
[data-testid="stExpander"], details { background-color: #FFFFFF !important; border: 1.5px solid #94A3B8 !important; border-left: 6px solid #183868 !important; border-radius: 10px !important; margin-bottom: 10px !important; }
[data-testid="stExpander"] summary, [data-testid="stExpander"] summary *, details > summary, details > summary * { background-color: #FFFFFF !important; color: #183868 !important; -webkit-text-fill-color: #183868 !important; font-weight: 700 !important; opacity: 1 !important; }
.stButton > button { border-radius: 10px !important; font-weight: 700 !important; min-height: 48px !important; background-color: #FFFFFF !important; color: #183868 !important; -webkit-text-fill-color: #183868 !important; border: 1.5px solid #183868 !important; }
.stButton > button * { color: #183868 !important; -webkit-text-fill-color: #183868 !important; }
.stButton > button[kind="primary"] { background-color: #183868 !important; border-color: #183868 !important; color: #FFFFFF !important; -webkit-text-fill-color: #FFFFFF !important; }
.stButton > button[kind="primary"] * { color: #FFFFFF !important; -webkit-text-fill-color: #FFFFFF !important; }
input, select, textarea { color: #111827 !important; -webkit-text-fill-color: #111827 !important; background-color: #FFFFFF !important; }
.fiori-header { background: linear-gradient(90deg, #183868 0%, #244E8E 100%) !important; color: #FFFFFF !important; padding: 12px 18px; border-radius: 12px; margin-bottom: 14px; display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px; }
.fiori-header *, .fiori-header div { color: #FFFFFF !important; -webkit-text-fill-color: #FFFFFF !important; }
.fiori-card { background: #FFFFFF !important; border-radius: 10px; padding: 12px 14px; border: 1px solid #CBD5E1; border-left: 5px solid #183868; margin-bottom: 10px; }
.fiori-kpi { background: #FFFFFF !important; border-radius: 10px; padding: 10px; text-align: center; border: 1px solid #CBD5E1; }
</style>""", unsafe_allow_html=True)

st.markdown("""<div class="fiori-header"><div style="background:#FFFFFF; padding:5px 13px; border-radius:8px; display:inline-flex; align-items:center;"><svg width="156" height="40" viewBox="0 0 210 56" fill="none"><defs><linearGradient id="objArcGrad" x1="20" y1="6" x2="20" y2="50" gradientUnits="userSpaceOnUse"><stop offset="0%" stop-color="#183868"/><stop offset="52%" stop-color="#274E8A"/><stop offset="100%" stop-color="#C0392B"/></linearGradient></defs><path d="M 38 7 A 23 23 0 1 0 38 49" stroke="url(#objArcGrad)" stroke-width="3.6" stroke-linecap="round" fill="none"/><path d="M 36 14 A 15 15 0 1 0 36 42" stroke="#2D7A7E" stroke-width="3.0" stroke-linecap="round" fill="none"/><text x="27" y="36" fill="#183868" font-family="'Segoe UI', Arial, sans-serif" font-size="27" font-weight="700">objektus</text></svg></div><div style="font-size:0.84rem;">SAP Business One Service · beren.io IoT · HKV · Wasser · Wärme · Rauchmelder</div></div>""", unsafe_allow_html=True)
GERAETE_SVGS = {
    "Heizkostenverteiler": '<svg width="32" height="32" viewBox="0 0 36 36" fill="none"><rect x="9" y="3" width="18" height="30" rx="3" fill="#E2E8F0" stroke="#183868" stroke-width="2"/><rect x="12" y="7" width="12" height="7" rx="1" fill="#183868"/></svg>',
    "Wasserzähler": '<svg width="32" height="32" viewBox="0 0 36 36" fill="none"><circle cx="18" cy="18" r="11" fill="#E0F2FE" stroke="#0284C7" stroke-width="2.2"/></svg>',
    "Wärmezähler": '<svg width="32" height="32" viewBox="0 0 36 36" fill="none"><rect x="6" y="4" width="24" height="18" rx="3" fill="#FEF3C7" stroke="#D97706" stroke-width="2"/></svg>',
    "Rauchwarnmelder": '<svg width="32" height="32" viewBox="0 0 36 36" fill="none"><circle cx="18" cy="18" r="14" fill="#F8FAFC" stroke="#334155" stroke-width="2"/><circle cx="18" cy="18" r="2.5" fill="#DC2626"/></svg>'
}
SPARTE_KURZ = {"Heizkostenverteiler": "[HKV]", "Wasserzähler": "[WZ]", "Wärmezähler": "[WMZ]", "Rauchwarnmelder": "[RWM]"}

def zeige_geraete_badge(sparte: str, sap_eq_nr: str, raum: str):
    svg = GERAETE_SVGS.get(sparte, GERAETE_SVGS["Heizkostenverteiler"])
    st.markdown(f'<div class="fiori-card" style="display:flex; align-items:center; gap:12px;">{svg}<div><div style="font-size:0.96rem; font-weight:700; color:#183868;">{sparte} · {sap_eq_nr}</div><div style="font-size:0.8rem; color:#556B82;">Einbauort: {raum}</div></div></div>', unsafe_allow_html=True)

def foto_eingabe_mobil(label: str, key_prefix: str):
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

class DirekterSupabaseClient:
    def __init__(self, url: str, key: str):
        self.base_url = url.rstrip("/") + "/rest/v1"
        self.headers = {"apikey": key, "Authorization": f"Bearer {key}", "Content-Type": "application/json", "Prefer": "return=representation"}
    def table(self, tabellen_name: str):
        return _RestQuery(self.base_url, self.headers, tabellen_name)

class _RestQuery:
    def __init__(self, base_url: str, headers: dict, tabelle: str):
        self.url, self.headers, self.params, self.method, self.payload = f"{base_url}/{tabelle}", headers, [], "GET", None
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
        self.method, self.payload = "PATCH", json.dumps(daten).encode("utf-8")
        return self
    def insert(self, daten: dict):
        self.method, self.payload = "POST", json.dumps(daten).encode("utf-8")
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
            raise RuntimeError(f"Supabase HTTP {e.code}: {e.read().decode('utf-8', errors='ignore')[:250]}")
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

VISUALTHERM_GRUPPEN = ["Plattenheizkörper", "Stahl-Gliederradiator", "Guss-Gliederradiator", "Röhrenradiator", "Badheizkörper", "Konvektor", "Design- & Vertikalheizkörper", "Sockel- & Heizleiste", "Sonder- / Rippenrohrheizkörper"]

def erstelle_montage_pdf(df_protokoll: pd.DataFrame, titel_info: str) -> bytes:
    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.add_page()
    pdf.set_fill_color(24, 56, 104)
    pdf.rect(0, 0, 297, 22, "F")
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 14, "objektus - SAP Serviceabruf & Verortungs-Protokoll", ln=1, align="L")
    pdf.set_text_color(30, 30, 30)
    pdf.set_font("Helvetica", "", 9)
    pdf.ln(3)
    pdf.cell(0, 6, f"Auftrag / Liegenschaft: {titel_info} | Stand: {datetime.now().strftime('%d.%m.%Y %H:%M Uhr')}", ln=1)
    spalten = [("SAP-Call", 24), ("Wohnung", 36), ("Raum", 32), ("Sparte", 28), ("Herst. & SN", 50), ("Typ", 42), ("Status", 65)]
    pdf.set_fill_color(230, 238, 248)
    pdf.set_font("Helvetica", "B", 8)
    for titel, breite in spalten:
        pdf.cell(breite, 8, titel, border=1, fill=True)
    pdf.ln()
    pdf.set_font("Helvetica", "", 8)
    for _, r in df_protokoll.iterrows():
        vals = [str(r.get("sap_serviceabruf_id") or "-")[:12], str(r.get("nutzungseinheit") or "-")[:20], str(r.get("raum_bezeichnung") or "-")[:18], str(r.get("geraete_sparte") or "HKV")[:15], f"{r.get('hkv_hersteller') or '-'} | {r.get('hkv_seriennummer') or '-'}"[:28], str(r.get("typ") or "-")[:24], str(r.get("pruef_status") or "-")[:35]]
        for val, (_, breite) in zip(vals, spalten):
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
            k1.markdown(f'<div class="fiori-kpi"><div style="font-size:1.3rem; font-weight:700; color:#183868;">{len(liegenschaften)}</div><div style="font-size:0.78rem;">Tages-Liegenschaften</div></div>', unsafe_allow_html=True)
            k2.markdown(f'<div class="fiori-kpi"><div style="font-size:1.3rem; font-weight:700; color:#D97706;">{ges_all - erl_all}</div><div style="font-size:0.78rem;">Offene Positionen</div></div>', unsafe_allow_html=True)
            k3.markdown(f'<div class="fiori-kpi"><div style="font-size:1.3rem; font-weight:700; color:#107E3E;">{erl_all}</div><div style="font-size:0.78rem;">Erledigt</div></div>', unsafe_allow_html=True)
            st.markdown("#### 🏘️ 1. Tages-Liegenschaften (antippen zum Öffnen)")
            for i_l, lieg_lbl in enumerate(liegenschaften):
                sub_l = df_plan[df_plan["liegenschaft"] == lieg_lbl]
                e_l = len(sub_l[sub_l["pruef_status"].astype(str).str.contains("Freigegeben|Büro|Fehltermin|Montiert", na=False)])
                if st.button(f"🏘️ {lieg_lbl}\n{sub_l['sap_serviceabruf_id'].nunique()} Serviceabruf(e) · {sub_l['nutzungseinheit'].nunique()} Wohnungen · {e_l}/{len(sub_l)} Geräte erledigt", key=f"open_lieg_{i_l}", use_container_width=True):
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
                for i_c, sc_id in enumerate(service_abrufe):
                    sub_sc = df_l[df_l["sap_serviceabruf_id"] == sc_id]
                    e_sc = len(sub_sc[sub_sc["pruef_status"].astype(str).str.contains("Freigegeben|Büro|Fehltermin|Montiert", na=False)])
                    if st.button(f"📋 Serviceabruf {sc_id}\n{sub_sc['nutzungseinheit'].nunique()} Wohnungen · {e_sc}/{len(sub_sc)} Geräte erledigt", key=f"open_sc_{i_c}", use_container_width=True):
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
                    for i_w, whg in enumerate(wohnungen):
                        sub_w = df_sc[df_sc["nutzungseinheit"] == whg]
                        haus_w = str(sub_w["haus_bezeichnung"].iloc[0] or "Haus 1")
                        gs_w = str(sub_w["geschoss_lage"].iloc[0] or "").strip()
                        e_w = len(sub_w[sub_w["pruef_status"].astype(str).str.contains("Freigegeben|Büro|Fehltermin|Montiert", na=False)])
                        ft_w = sub_w["pruef_status"].astype(str).str.contains("Fehltermin", na=False).any()
                        amp = "🟠" if ft_w else ("🟢" if e_w == len(sub_w) else ("🟡" if e_w > 0 else "🔴"))
                        if st.button(f"{amp} {whg} ({haus_w} · {gs_w}) [{e_w}/{len(sub_w)}]", key=f"open_whg_{i_w}", use_container_width=True):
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
                    st.markdown(f"### 🚪 {sel_ne} · {sel_haus} ({sel_geschoss})")

                    cl_key = f"checklisten_{sel_call}_{sel_ne}"
                    if cl_key not in st.session_state:
                        st.session_state[cl_key] = ["Standard-Checkliste (Gerätemontage & Verortung)"]
                    cl_c1, cl_c2 = st.columns([2, 1])
                    akt_checkliste = cl_c1.selectbox("📑 Aktive Checkliste", st.session_state[cl_key], key=f"sel_cl_{sel_ne}")
                    with cl_c2:
                        if st.button("➕ Neue Checkliste", key=f"btn_new_cl_{sel_ne}", use_container_width=True):
                            st.session_state[f"show_cl_form_{sel_ne}"] = not st.session_state.get(f"show_cl_form_{sel_ne}", False)
                    if st.session_state.get(f"show_cl_form_{sel_ne}", False):
                        nc1, nc2 = st.columns([3, 1])
                        neue_cl_name = nc1.selectbox("Vorlage", ["Erstmontage-Checkliste (Neubau)", "Nachrüstung / Tausch", "Rauchwarnmelder DIN 14676"], key=f"cl_tpl_{sel_ne}")
                        if nc2.button("✅ Öffnen", key=f"cl_add_ok_{sel_ne}", type="primary", use_container_width=True):
                            if neue_cl_name not in st.session_state[cl_key]:
                                st.session_state[cl_key].append(neue_cl_name)
                            st.session_state[f"show_cl_form_{sel_ne}"] = False
                            st.rerun()

                    sub_tab_check, sub_tab_ft, sub_tab_info = st.tabs([f"🔧 {akt_checkliste} ({len(df_ne)})", "🚪 Fehltermin", f"📐 Übersicht ({format_de_zahl(gesamt_qm_ne, 1)} m²)"])
                    with sub_tab_ft:
                        klingel_foto = foto_eingabe_mobil("Klingelschild / Türschild", f"kl_{sel_call}_{sel_ne}")
                        if klingel_foto and st.button("📸 Fehltermin speichern", type="primary", use_container_width=True):
                            k_res = agent_klingelschild_pruefung(foto_auf_max_kb(klingel_foto.getvalue(), 280))
                            if not k_res.ist_echtes_klingelschild:
                                st.error("Bitte direkt das Klingelschild fotografieren.")
                            else:
                                zeit_jetzt = datetime.now().strftime("%d.%m.%Y %H:%M:%S")
                                for _, r_ft in df_ne.iterrows():
                                    supabase.table("gescannte_heizkoerper_sap").update({"pruef_status": f"Fehltermin ({k_res.erkannter_name})", "erfasst_am": zeit_jetzt, "sap_sync_status": "Bereit für SAP-Rücksync"}).eq("id", int(r_ft["id"])).execute()
                                st.cache_data.clear()
                                st.success("Fehltermin gespeichert!")
                                st.rerun()

                    with sub_tab_info:
                        st.metric("Gesamte erfasste Raumfläche", f"{format_de_zahl(gesamt_qm_ne, 1)} m²")
                        st.dataframe(df_ne[["raum_bezeichnung", "raum_flaeche_qm", "geraete_sparte", "hkv_hersteller", "hkv_seriennummer", "pruef_status"]], use_container_width=True, hide_index=True)
                    with sub_tab_check:
                        with st.expander("➕ Neuen Raum / Neues Gerät anlegen (Erstmontage)"):
                            n1, n2, n3 = st.columns(3)
                            neu_sparte = n1.selectbox("Sparte", ["Heizkostenverteiler", "Wasserzähler", "Wärmezähler", "Rauchwarnmelder"], key=f"new_sp_{sel_ne}")
                            neu_raum = n2.text_input("Raum", value="Wohnzimmer", key=f"new_rm_{sel_ne}")
                            neu_qm = n3.number_input("m²", 0.0, 500.0, 20.0, 0.5, key=f"new_qm_{sel_ne}")
                            n4, n5 = st.columns(2)
                            neu_ort = n4.text_input("Ort", value="Unter Fenster", key=f"new_ort_{sel_ne}")
                            neu_hst = n5.selectbox("Hersteller", ["Engelmann", "Sontex", "Lorenz", "Wassergeräte", "Zenner", "Qundis", "Allmess", "Ei-Electronics", "Hager", "Hekatron", "Lupus", "FireAngel"], key=f"new_hst_{sel_ne}")
                            if st.button("✅ Raum & Gerät anlegen", key=f"btn_add_eq_{sel_ne}", type="primary", use_container_width=True):
                                supabase.table("gescannte_heizkoerper_sap").insert({"erfassungs_herkunft": "MONTEUR-ERSTAUSSTATTUNG", "sap_serviceabruf_id": sel_call, "sap_aktivitaet_id": sel_akt_id, "sap_equipment_id": f"VORORT-{datetime.now().strftime('%H%M%S')}", "liegenschaft": akt_lieg_name, "haus_bezeichnung": sel_haus, "nutzungseinheit": sel_ne, "geschoss_lage": sel_geschoss, "raum_bezeichnung": neu_raum.strip(), "raum_flaeche_qm": float(neu_qm), "montage_ort": neu_ort.strip(), "geraete_sparte": neu_sparte, "hkv_hersteller": neu_hst, "pruef_status": "Offen (Erstausstattung)"}).execute()
                                st.cache_data.clear()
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
                                v1, v2 = st.columns(2)
                                raum_neu = v1.text_input("Raumbezeichnung", value=raum, key=f"rm_{eq_id}")
                                qm_neu = v2.number_input("Raumfläche (m²)", 0.0, 500.0, raum_qm, 0.5, key=f"qm_{eq_id}")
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
                                        st.info(f"📋 **SAP-Vorgabe:** {vorgabe_typ} · {vorlage.get('bauhoehe_mm')}×{vorlage.get('baulaenge_mm')}×{vorlage.get('bautiefe_mm') or 100} mm")
                                        m1, m2 = st.columns(2)
                                        if m1.button("✅ Vorhandene SAP-Daten übernehmen", key=f"mod_ok_{eq_id}", type="primary" if st.session_state.get(f"hk_mod_{eq_id}", "übernehmen") == "übernehmen" else "secondary", use_container_width=True):
                                            st.session_state[f"hk_mod_{eq_id}"] = "übernehmen"
                                            st.rerun()
                                        if m2.button("✏️ Abweichung / Bitte Daten neu eingeben", key=f"mod_neu_{eq_id}", type="primary" if st.session_state.get(f"hk_mod_{eq_id}", "übernehmen") == "eingabe" else "secondary", use_container_width=True):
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
                                        vt1, vt2 = st.columns(2)
                                        vt_gruppe = vt1.selectbox("Heizkörper-Gruppe", VISUALTHERM_GRUPPEN, key=f"vt_grp_{eq_id}")
                                        vt_profil = vt2.selectbox("Formmerkmal", ["Profiliert (mit Sicken)", "Glatt / Plan", "Säulen / Glieder", "Rundrohre / Sprossen", "Lamellen / Konvektor"], key=f"vt_prof_{eq_id}")
                                        if "Glieder" in vt_gruppe or "Röhren" in vt_gruppe:
                                            g1, g2, g3 = st.columns(3)
                                            vt_rip = g1.number_input("Anzahl Glieder / Rippen", 2, 80, 12, 1, key=f"vt_rip_{eq_id}")
                                            vt_h = g2.number_input("Bauhöhe / Nabenabstand (mm)", 150, 2500, int(vorlage.get("bauhoehe_mm") or 600), 50, key=f"vt_h_{eq_id}")
                                            vt_t = g3.number_input("Bautiefe / Säulen (mm)", 60, 300, 160, 10, key=f"vt_t_{eq_id}")
                                            vt_l = int(vt_rip * 45)
                                            vt_typ_man = f"{vt_gruppe} ({vt_rip} Glieder)"
                                            mass_info = f"{vt_gruppe}, {vt_rip} Glieder, Höhe {vt_h} mm, Tiefe {vt_t} mm"
                                        elif "Badheizkörper" in vt_gruppe:
                                            b1, b2, b3 = st.columns(3)
                                            vt_stb = b1.number_input("Anzahl Stäbe / Sprossen", 4, 60, 20, 1, key=f"vt_stb_{eq_id}")
                                            vt_h = b2.number_input("Bauhöhe (mm)", 400, 2500, int(vorlage.get("bauhoehe_mm") or 1200), 50, key=f"vt_h_{eq_id}")
                                            vt_l = b3.number_input("Baubreite (mm)", 300, 1200, int(vorlage.get("baulaenge_mm") or 600), 50, key=f"vt_l_{eq_id}")
                                            vt_t = 35
                                            vt_typ_man = f"Badheizkörper ({vt_stb} Stäbe)"
                                            mass_info = f"Badheizkörper, {vt_stb} Stäbe, Höhe {vt_h} mm, Breite {vt_l} mm"
                                        else:
                                            p1, p2, p3 = st.columns(3)
                                            vt_h = p1.number_input("Bauhöhe (mm)", 100, 3000, int(vorlage.get("bauhoehe_mm") or 600), 50, key=f"vt_h_{eq_id}")
                                            vt_l = p2.number_input("Baulänge (mm)", 200, 4000, int(vorlage.get("baulaenge_mm") or 1000), 50, key=f"vt_l_{eq_id}")
                                            vt_t = p3.number_input("Bautiefe (mm)", 30, 300, int(vorlage.get("bautiefe_mm") or 100), 5, key=f"vt_t_{eq_id}")
                                            vt_typ_man = st.text_input("Typ (wird durch Foto-Scan bestimmt)", value=vorgabe_typ, key=f"vt_typ_{eq_id}")
                                            mass_info = f"{vt_gruppe}, Höhe {vt_h} mm, Länge {vt_l} mm, Tiefe {vt_t} mm"

                                        hk_f1 = foto_eingabe_mobil("Heizkörper Foto 1 (Frontal)", f"hk1_{eq_id}")
                                        hk_f2 = foto_eingabe_mobil("Heizkörper Foto 2 (Seite / Tiefe)", f"hk2_{eq_id}")
                                        if (hk_f1 or hk_f2) and st.button("🤖 Mit Messwerten & Foto in 6.619er-DB bestimmen", key=f"hk_btn_{eq_id}", type="primary", use_container_width=True):
                                            try:
                                                opt_b = [foto_auf_max_kb(f.getvalue(), 280) for f in [hk_f1, hk_f2] if f]
                                                vis = agent_1_vision(opt_b, mass_info)
                                                kat = agent_3_katalog_pruefung(vt_gruppe, vis.typ_erkannt, int(vt_h), int(vt_l), int(vt_t), vis.front_beschaffenheit, vis.anzahl_lagen, vis.anzahl_konvektoren, str(vorlage.get("hkv_hersteller") or "Engelmann"))
                                                st.session_state[f"scan_res_{eq_id}"] = {"vis": vis.model_dump(), "geo": {"bauhoehe_mm": int(vt_h), "berechnete_laenge_mm": int(vt_l), "bautiefe_mm": int(vt_t)}, "kat": kat}
                                                scan_data = st.session_state[f"scan_res_{eq_id}"]
                                                st.success(f"✅ {kat.get('katalog_quelle')}: **{kat['typ']}** ({vt_h}×{vt_l}×{vt_t} mm) | {kat['leistung_75_65_20']} W")
                                            except Exception as ex:
                                                st.error(f"Hinweis: {ex}")
                                        if scan_data:
                                            kat = scan_data["kat"]
                                            st.info(f"DIN EN 834: Pflicht-HKV: **{kat['anzahl_hkv_pflicht']}** | KQ: **{format_de_zahl(kat['kq_wert'], 4)}** | KC: **{format_de_zahl(kat['kc_wert_richtwert'], 3)}**")
                                sap_hersteller = str(vorlage.get("hkv_hersteller") or "Engelmann")
                                st.text_input(f"{sparte}-Hersteller", value=sap_hersteller, disabled=True, key=f"sap_hst_{eq_id}")
                                sechser_ausnahme = st.checkbox("Sonderregel: 6-Zeichen-Kennung (Ziffern + Buchstaben erlaubt, sonst streng 8 Ziffern)", key=f"reg6_{eq_id}")
                                ger_foto = foto_eingabe_mobil(f"{sparte} DataMatrix / QR / Barcode", f"ger_{eq_id}")
                                if ger_foto is not None:
                                    f_hash = hash(ger_foto.getvalue())
                                    if st.session_state.get(f"last_scan_hash_{eq_id}") != f_hash:
                                        g_res = agent_universal_geraet_scan(foto_auf_max_kb(ger_foto.getvalue(), 280), sparte)
                                        st.session_state[f"last_scan_hash_{eq_id}"] = f_hash
                                        st.session_state[f"ger_sn_{eq_id}"] = g_res.seriennummer
                                        if g_res.aes_key_erkannt:
                                            st.session_state[f"ger_aes_{eq_id}"] = g_res.aes_key_erkannt
                                        if g_res.zaehlerstand_aktuell:
                                            st.session_state[f"ger_st_neu_{eq_id}"] = g_res.zaehlerstand_aktuell

                                gescannte_sn = st.session_state.get(f"ger_sn_{eq_id}", str(vorlage.get("hkv_seriennummer") or ""))
                                if gescannte_sn:
                                    _clean = re.sub(r"[^A-Z0-9]", "", gescannte_sn.upper())
                                    if sechser_ausnahme and len(_clean) >= 6:
                                        gescannte_sn = _clean[-6:]
                                    elif not sechser_ausnahme and re.findall(r"\d{8}", _clean):
                                        gescannte_sn = re.findall(r"\d{8}", _clean)[-1]
                                sn_ok, sn_msg = pruefe_seriennummer_streng(gescannte_sn, sechser_ausnahme)
                                if gescannte_sn:
                                    (st.success if sn_ok else st.error)(f"{'✅' if sn_ok else '🚨'} {sn_msg}")

                                st.text_input(f"{sparte}-Seriennummer", value=gescannte_sn, disabled=True, key=f"sn_locked_{eq_id}")
                                aes_key_val = st.text_input("AES-128-Schlüssel (beren.io)", value=st.session_state.get(f"ger_aes_{eq_id}", str(vorlage.get("aes_key") or "")), max_chars=32, key=f"aes_{eq_id}")
                                st_alt_val = str(vorlage.get("zaehlerstand_alt") or "")
                                st_neu_val = st.session_state.get(f"ger_st_neu_{eq_id}", str(vorlage.get("zaehlerstand_neu") or "0,000"))
                                if sparte in ["Wasserzähler", "Wärmezähler"]:
                                    z1, z2 = st.columns(2)
                                    st_alt_val = z1.text_input("Zählerstand Alt", value=st_alt_val, key=f"z_alt_{eq_id}")
                                    st_neu_val = z2.text_input("Zählerstand Neu", value=st_neu_val, key=f"z_neu_{eq_id}")

                                mc1, mc2 = st.columns(2)
                                if mc1.button("✅ Direkt tauschbar", key=f"t_ok_{eq_id}", use_container_width=True):
                                    st.session_state[f"tausch_{eq_id}"] = "Direkt tauschbar"
                                if mc2.button("🚫 Verbaut / Nicht zugänglich", key=f"t_no_{eq_id}", use_container_width=True):
                                    st.session_state[f"tausch_{eq_id}"] = "Verbaut / Nicht zugänglich"
                                tausch_akt = st.session_state.get(f"tausch_{eq_id}", "Direkt tauschbar")
                                behinderung = st.selectbox("Baubehinderungsanzeige", ["✅ Nein – Alles in Ordnung", "⚠️ Ja – Baubehinderungsanzeige"], index=1 if "Verbaut" in tausch_akt else 0, key=f"beh_{eq_id}")
                                notiz_akt = st.text_input("Baustellen-Notiz", value=str(vorlage.get("notiz") or ""), key=f"notiz_{eq_id}")
                                din_bestaetigt = st.checkbox("Fachgerechte Montage & Verortung bestätigt", value=True, key=f"din_{eq_id}")

                                if st.button("💾 Rechtssicher speichern & abschließen", key=f"save_{eq_id}", type="primary", use_container_width=True):
                                    if not din_bestaetigt:
                                        st.error("Bitte Bestätigung anhaken.")
                                    elif sparte == "Heizkostenverteiler" and hk_modus == "geschlossen":
                                        st.error("Bitte zuerst auf 'Bitte Heizkörper-Daten eingeben' klicken!")
                                    elif "Direkt tauschbar" in tausch_akt and not sn_ok:
                                        st.error(f"Speichern gesperrt: {sn_msg}")
                                    else:
                                        zeit_jetzt = datetime.now().strftime("%d.%m.%Y %H:%M:%S")
                                        update_daten = {"raum_bezeichnung": raum_neu.strip(), "raum_flaeche_qm": float(qm_neu), "hkv_hersteller": sap_hersteller, "hkv_seriennummer": gescannte_sn.strip(), "aes_key": aes_key_val.strip().upper(), "zaehlerstand_alt": st_alt_val.strip(), "zaehlerstand_neu": st_neu_val.strip(), "erfasst_am": zeit_jetzt, "notiz": f"[{tausch_akt}] {notiz_akt}".strip(), "sap_sync_status": "Bereit für SAP-Rücksync", "pruef_status": "Freigegeben / Montiert" if ("Direkt tauschbar" in tausch_akt and "Nein" in behinderung) else "Büro-Prüfung (Baubehinderung)"}
                                        if sparte == "Heizkostenverteiler" and scan_data:
                                            geo, kat = scan_data["geo"], scan_data["kat"]
                                            update_daten.update({"typ": kat["typ"], "bauhoehe_mm": geo["bauhoehe_mm"], "baulaenge_mm": geo["berechnete_laenge_mm"], "bautiefe_mm": geo["bautiefe_mm"], "leistung_75_65_20": kat["leistung_75_65_20"], "leistung_55_45_20": kat["leistung_55_45_20"], "kq_wert": kat["kq_wert"], "kc_wert": kat["kc_wert_richtwert"], "k_ges_faktor": kat["k_ges_einheitsskala"], "anzahl_hkv": kat["anzahl_hkv_pflicht"]})
                                        supabase.table("gescannte_heizkoerper_sap").update(update_daten).eq("id", eq_id).execute()
                                        st.cache_data.clear()
                                        st.success("Gespeichert!")
                                        st.rerun()

with tab_buero:
    st.subheader("🖥️ Büro-Zentrale: SAP Business One & beren.io IoT-Cloud")
    if not df_alle.empty:
        df_buero = df_alle[~df_alle["erfassungs_herkunft"].astype(str).str.contains("KATALOG-STAMMDATEN", na=False)].copy()
        st.dataframe(df_buero[["id", "sap_serviceabruf_id", "sap_aktivitaet_id", "liegenschaft", "nutzungseinheit", "raum_bezeichnung", "geraete_sparte", "hkv_hersteller", "hkv_seriennummer", "aes_key", "pruef_status", "sap_sync_status"]], use_container_width=True, hide_index=True)
        c1, c2, c3 = st.columns(3)
        c1.download_button("📤 SAP B1 Rück-Sync (CSV)", data=df_buero.to_csv(sep=";", index=False, encoding="utf-8-sig").encode("utf-8-sig"), file_name=f"SAP_B1_RueckSync_{datetime.now().strftime('%Y%m%d_%H%M')}.csv", mime="text/csv", use_container_width=True)
        c2.download_button("🌐 beren.io Provisionierung (CSV)", data=df_buero[["hkv_seriennummer", "hkv_hersteller", "geraete_sparte", "aes_key", "liegenschaft", "nutzungseinheit"]].to_csv(sep=";", index=False, encoding="utf-8-sig").encode("utf-8-sig"), file_name=f"beren_io_provision_{datetime.now().strftime('%Y%m%d_%H%M')}.csv", mime="text/csv", use_container_width=True)
        lieg_name = str(df_buero["liegenschaft"].iloc) if not df_buero.empty else "Gesamtbestand"
        c3.download_button("📄 Verortungs-Protokoll (PDF)", data=erstelle_montage_pdf(df_buero, lieg_name), file_name=f"Objektus_Protokoll_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf", mime="application/pdf", use_container_width=True)