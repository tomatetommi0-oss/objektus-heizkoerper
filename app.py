import pandas as pd
import streamlit as st
from supabase import create_client
from ki_motor import bild_optimieren, agent_1_vision, agent_2_geometer, agent_3_datenbank
from sap_connector import SAPBusinessOneConnector, lade_sap_demo_oder_csv

SUPABASE_URL = "https://tlklzorrsbpeozvbhiva.supabase.co"
SUPABASE_KEY = "sb_publishable_l6ftIWzsxD-PCHKt7DPhGA_RBqD6ha4"

st.set_page_config(page_title="Objektus Heizkörper-Scanner", page_icon="◐", layout="centered")

@st.cache_resource
def get_supabase():
    return create_client(SUPABASE_URL, SUPABASE_KEY)

supabase = get_supabase()

st.markdown("""
<div style="display: flex; align-items: center; gap: 16px; margin-bottom: 10px; padding-top: 6px;">
    <svg width="52" height="52" viewBox="0 0 100 100" fill="none" xmlns="http://w3.org">
        <path d="M 55 10 A 40 40 0 0 0 10 50" stroke="#183868" stroke-width="6.5" stroke-linecap="butt"/>
        <path d="M 10 50 A 40 40 0 0 0 55 90" stroke="#D9414E" stroke-width="6.5" stroke-linecap="butt"/>
        <path d="M 52 22 A 28 28 0 0 0 22 50" stroke="#53B7D8" stroke-width="6.5" stroke-linecap="butt"/>
        <path d="M 22 50 A 28 28 0 0 0 52 78" stroke="#183868" stroke-width="6.5" stroke-linecap="butt"/>
    </svg>
    <div>
        <h1 style="margin: 0; font-size: 1.85rem; font-weight: 700; color: #183868; letter-spacing: -0.5px; line-height: 1.1;">Heizkörper- & HKV-Erfassung</h1>
        <span style="font-size: 0.85rem; color: #5A6A7E;">Live Cloud-Sync • SAP Business One • DIN EN 834</span>
    </div>
</div>
""", unsafe_allow_html=True)

tab_baum, tab_db, tab_sap = st.tabs([
    "📱 1. Erfassung vor Ort",
    "🗄️ 2. Cloud-Datenbank (Live)",
    "🔗 3. SAP B1 Sync"
])

if "sap_liste" not in st.session_state:
    st.session_state["sap_liste"] = lade_sap_demo_oder_csv()
if "checkliste_offen" not in st.session_state:
    st.session_state["checkliste_offen"] = False
if "aktiver_raum_datensatz" not in st.session_state:
    st.session_state["aktiver_raum_datensatz"] = {}

def lade_cloud_daten() -> pd.DataFrame:
    try:
        res = supabase.table("gescannte_heizkoerper_sap").select("*").order("id", desc=True).execute()
        return pd.DataFrame(res.data)
    except Exception as e:
        st.error(f"Supabase-Verbindungsfehler: {e}")
        return pd.DataFrame()

with tab_baum:
    sap_eintraege = st.session_state["sap_liste"]
    erledigte_df = lade_cloud_daten()
    erledigte_ids = set(erledigte_df["sap_equipment_id"].dropna().tolist()) if not erledigte_df.empty else set()

    with st.container(border=True):
        st.markdown("### 1️⃣ Liegenschaft")
        liegenschaften = sorted(list(set(
            f"{e['liegenschafts_nr']} | {e['strasse_hausnr']}, {e['plz_ort']}" for e in sap_eintraege
        )))
        liegenschaften.append("➕ Neue Liegenschaft anlegen")
        wahl_lg = st.selectbox("Liegenschaft wählen", liegenschaften, label_visibility="collapsed")

        if wahl_lg == "➕ Neue Liegenschaft anlegen":
            lg_nr_neu = st.text_input("Neue Liegenschafts-Nr.", value="LG-NEU-01")
            strasse_neu = st.text_input("Straße & Hausnummer", placeholder="z.B. Hauptstraße 10")
            plz_neu = st.text_input("PLZ & Ort", placeholder="z.B. 22303 Hamburg")
            lg_eintraege = []
        else:
            lg_nr_aktiv = wahl_lg.split(" | ")[0]
            lg_eintraege = [e for e in sap_eintraege if e["liegenschafts_nr"] == lg_nr_aktiv]

    with st.container(border=True):
        st.markdown("### 2️⃣ Haus & 3️⃣ Wohnung (Nutzer)")
        if lg_eintraege:
            h1, h2 = st.columns(2)
            haeuser = sorted(list(set(e["objekt_nr"] for e in lg_eintraege)))
            wahl_haus = h1.selectbox("Haus / Gebäude", haeuser)
            haus_eintraege = [e for e in lg_eintraege if e["objekt_nr"] == wahl_haus]
            wohnungen = sorted(list(set(e["nutzeinheit_whg"] for e in haus_eintraege)))
            wahl_whg = h2.selectbox("Wohnung / Nutzer", wohnungen)
            whg_geraete = [e for e in haus_eintraege if e["nutzeinheit_whg"] == wahl_whg]
            basis_info = whg_geraete[0]
            st.info(f"**Nutzer:** {basis_info['nutzeinheit_whg']} | **Etage:** {basis_info['etage_geschoss']} | **Adresse:** {basis_info['strasse_hausnr']}")
        else:
            wahl_haus = st.text_input("Haus / Gebäude-Nr.", value="Haus A")
            wahl_whg = st.text_input("Wohnung / Nutzername", placeholder="z.B. Whg. 01 – Müller")
            whg_geraete = []
            basis_info = {
                "liegenschafts_nr": lg_nr_neu if wahl_lg == "➕ Neue Liegenschaft anlegen" else "",
                "objekt_nr": wahl_haus,
                "strasse_hausnr": strasse_neu if wahl_lg == "➕ Neue Liegenschaft anlegen" else "",
                "plz_ort": plz_neu if wahl_lg == "➕ Neue Liegenschaft anlegen" else "",
                "nutzeinheit_whg": wahl_whg,
                "etage_geschoss": "EG",
                "hkv_hersteller": "Qundis"
            }

    st.markdown("### 4️⃣ Räume & Geräte in dieser Wohnung")
    for g in whg_geraete:
        ist_erledigt = g["sap_equipment_id"] in erledigte_ids
        col_text, col_btn = st.columns([3.2, 1.3])
        col_text.markdown(f"**{'✅' if ist_erledigt else '⏳'} {g['raum_bezeichnung']}** ({g['lage_im_raum']}) — *{g['qm_raum']} m²*")
        if col_btn.button("Öffnen", key=f"btn_{g['sap_equipment_id']}", use_container_width=True):
            st.session_state["aktiver_raum_datensatz"] = dict(g)
            st.session_state["checkliste_offen"] = True
            if "letzter_scan" in st.session_state:
                del st.session_state["letzter_scan"]

    if st.button("➕  NEUEN RAUM / HEIZKÖRPER IN DIESER WOHNUNG ERFASSEN", type="primary", use_container_width=True):
        st.session_state["aktiver_raum_datensatz"] = {
            "sap_equipment_id": f"NEU-{basis_info.get('liegenschafts_nr', 'LG')}-{len(erledigte_df)+1}",
            "liegenschafts_nr": basis_info.get("liegenschafts_nr", ""),
            "objekt_nr": basis_info.get("objekt_nr", wahl_haus),
            "strasse_hausnr": basis_info.get("strasse_hausnr", ""),
            "plz_ort": basis_info.get("plz_ort", ""),
            "nutzeinheit_whg": basis_info.get("nutzeinheit_whg", wahl_whg),
            "etage_geschoss": basis_info.get("etage_geschoss", "EG"),
            "raum_bezeichnung": "Wohnzimmer",
            "lage_im_raum": "Fenster mitte",
            "qm_raum": 18.0,
            "hkv_hersteller": basis_info.get("hkv_hersteller", "Qundis"),
            "quelle": "Neu vor Ort (+)"
        }
        st.session_state["checkliste_offen"] = True
        if "letzter_scan" in st.session_state:
            del st.session_state["letzter_scan"]
    if st.session_state["checkliste_offen"]:
        vorlage = st.session_state["aktiver_raum_datensatz"]
        st.divider()
        with st.container(border=True):
            c_head, c_close = st.columns([4, 1])
            c_head.subheader(f"📋 {vorlage.get('raum_bezeichnung', 'Raum')} ({vorlage.get('sap_equipment_id', '')})")
            if c_close.button("✖"):
                st.session_state["checkliste_offen"] = False
                st.rerun()

            st.markdown("#### 📸 Schritt 1: Foto aufnehmen")
            bilder_dateien = st.file_uploader("Kamera öffnen oder Fotos wählen (1x frontal + 1x von oben)", accept_multiple_files=True, key="checklist_uploader")

            if bilder_dateien:
                st.success(f"✅ {len(bilder_dateien)} Foto(s) bereit!")
                if st.button("🚀 JETZT KI-ANALYSE STARTEN", type="primary", use_container_width=True):
                    with st.spinner("🤖 KI wertet Foto aus..."):
                        optimierte = [bild_optimieren(f.getvalue()) for f in bilder_dateien]
                        vision = agent_1_vision(optimierte)
                        masse = agent_2_geometer(vision)
                        daten = agent_3_datenbank(vision.typ_erkannt, masse["bauhoehe_mm"], masse["berechnete_laenge_mm"], vision.front_beschaffenheit, vorlage.get("hkv_hersteller", "Qundis"))
                        st.session_state["letzter_scan"] = {"vision": vision, "daten": daten}

            if "letzter_scan" in st.session_state and st.session_state["letzter_scan"]["daten"]:
                vision = st.session_state["letzter_scan"]["vision"]
                daten = st.session_state["letzter_scan"]["daten"]
                st.markdown("#### ✅ Schritt 2: Erkannte Werte prüfen & speichern")
                k1, k2, k3 = st.columns(3)
                k1.metric("Typ", daten["typ"])
                k2.metric("Leistung", f"{daten['leistung_75_65_20']} W")
                k3.metric("K_Ges", f"{daten['k_ges_einheitsskala']}")

                f1, f2, f3, f4 = st.columns(4)
                f1.metric("KQ", f"{daten['kq_wert']}")
                f2.metric("KC", f"{daten['kc_wert_richtwert']}")
                f3.metric("KT", f"{daten['kt_wert_standard']}")
                f4.metric("HKV", f"{daten['anzahl_hkv_pflicht']} Stk.")
                st.info(f"**Montage:** {daten['montage_hoehe_vorgabe']} | {daten['montage_breite_vorgabe']}")

            st.markdown("#### 📝 Schritt 3: Raumdetails & Cloud-Speicherung")
            r1, r2, r3 = st.columns([2, 2, 1.3])
            raeume_liste = ["Wohnzimmer", "Schlafzimmer", "Kinderzimmer 1", "Kinderzimmer 2", "Küche", "Badezimmer", "Gäste-WC", "Flur / Diele", "Arbeitszimmer", "Esszimmer", "Keller", "Sonstiger Raum"]
            r_idx = raeume_liste.index(vorlage["raum_bezeichnung"]) if vorlage.get("raum_bezeichnung") in raeume_liste else 0
            raum_bezeichnung = r1.selectbox("Raum", raeume_liste, index=r_idx)

            lagen_liste = ["Fenster links", "Fenster mitte", "Fenster rechts", "Außenwand", "Innenwand", "Nische", "Türseite"]
            l_idx = lagen_liste.index(vorlage["lage_im_raum"]) if vorlage.get("lage_im_raum") in lagen_liste else 1
            lage_im_raum = r2.selectbox("Verortung", lagen_liste, index=l_idx)
            qm_raum = r3.number_input("Fläche (m²)", min_value=1.0, max_value=500.0, value=float(vorlage.get("qm_raum", 18.0)), step=0.5)

            e1, e2, e3 = st.columns(3)
            etagen_liste = ["KG / Keller", "Souterrain", "EG", "HP", "1. OG", "2. OG", "3. OG", "4. OG", "5. OG", "DG"]
            e_idx = etagen_liste.index(vorlage["etage_geschoss"]) if vorlage.get("etage_geschoss") in etagen_liste else 2
            etage_geschoss = e1.selectbox("Geschoss", etagen_liste, index=e_idx)

            hkv_liste = ["Engelmann", "Qundis", "Allmess", "Neutral / DIN"]
            h_idx = hkv_liste.index(vorlage["hkv_hersteller"]) if vorlage.get("hkv_hersteller") in hkv_liste else 1
            hkv_wahl = e2.selectbox("HKV-Hersteller", hkv_liste, index=h_idx)
            sap_eq_id = e3.text_input("Gerät- / SAP-ID", value=vorlage.get("sap_equipment_id", ""))
            notiz = st.text_input("Notiz (optional)", placeholder="z.B. Nische, Ventil klemmt")

            if "letzter_scan" in st.session_state and st.session_state["letzter_scan"]["daten"]:
                daten = st.session_state["letzter_scan"]["daten"]
                watt_pro_qm = round(daten["leistung_75_65_20"] / qm_raum, 1)
                if st.button("💾 JETZT IN CLOUD-DATENBANK SPEICHERN", type="primary", use_container_width=True):
                    neuer_eintrag = {
                        "erfassungs_herkunft": vorlage.get("quelle", "Checkliste"),
                        "sap_equipment_id": sap_eq_id,
                        "liegenschafts_nr": vorlage.get("liegenschafts_nr", ""),
                        "objekt_nr": vorlage.get("objekt_nr", ""),
                        "strasse_hausnr": vorlage.get("strasse_hausnr", ""),
                        "plz_ort": vorlage.get("plz_ort", ""),
                        "nutzeinheit_whg": vorlage.get("nutzeinheit_whg", ""),
                        "etage_geschoss": etage_geschoss,
                        "raum_bezeichnung": raum_bezeichnung,
                        "lage_im_raum": lage_im_raum,
                        "qm_raum": float(qm_raum),
                        "watt_pro_qm": float(watt_pro_qm),
                        "hkv_hersteller": hkv_wahl,
                        "typ": daten["typ"],
                        "bauhoehe_mm": int(daten["bauhoehe_mm"]),
                        "baulaenge_mm": int(daten["baulaenge_mm"]),
                        "bautiefe_mm": int(daten["bautiefe_mm"]),
                        "leistung_75_65_20": int(daten["leistung_75_65_20"]),
                        "leistung_55_45_20": int(daten["leistung_55_45_20"]),
                        "kq_wert": float(daten["kq_wert"]),
                        "kc_wert": float(daten["kc_wert_richtwert"]),
                        "kt_wert": float(daten["kt_wert_standard"]),
                        "k_ges_faktor": float(daten["k_ges_einheitsskala"]),
                        "anzahl_hkv": int(daten["anzahl_hkv_pflicht"]),
                        "montage_vorgabe": f"{daten['montage_hoehe_vorgabe']} | {daten['montage_breite_vorgabe']}",
                        "notiz": notiz
                    }
                    supabase.table("gescannte_heizkoerper_sap").insert(neuer_eintrag).execute()
                    del st.session_state["letzter_scan"]
                    st.session_state["checkliste_offen"] = False
                    st.toast("Live in Supabase Cloud gespeichert!", icon="☁️")
                    st.rerun()

with tab_db:
    st.subheader("🗄️ Live Cloud-Datenbank (Handy & Laptop synchron)")
    if st.button("🔄 Datenbank jetzt neu laden", use_container_width=True):
        st.rerun()
    df = lade_cloud_daten()
    if not df.empty:
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Heizkörper", f"{len(df)} Stk.")
        m2.metric("Gesamtleistung", f"{round(df['leistung_75_65_20'].sum() / 1000, 2)} kW")
        m3.metric("Erfasste Fläche", f"{round(df['qm_raum'].sum(), 1)} m²")
        m4.metric("HKV gesamt", f"{int(df['anzahl_hkv'].sum())} Stk.")

        suchbegriff = st.text_input("🔍 Datenbank durchsuchen (nach Liegenschaft, Wohnung, Raum oder Typ)")
        if suchbegriff:
            df_gefiltert = df[df.apply(lambda row: suchbegriff.lower() in str(row).lower(), axis=1)]
        else:
            df_gefiltert = df

        st.dataframe(df_gefiltert, use_container_width=True)

        csv = df_gefiltert.to_csv(index=False, sep=";").encode("utf-8-sig")
        st.download_button(
            "📥 SAP Business One Import-Datei (CSV) herunterladen",
            data=csv,
            file_name="sap_b1_cloud_auswertung.csv",
            mime="text/csv",
            type="primary",
            use_container_width=True
        )

        with st.expander("🗑️ Einzelnen Datensatz aus Cloud-Datenbank löschen"):
            loesch_id = st.number_input("ID des zu löschenden Eintrags", min_value=1, step=1)
            if st.button("Eintrag unwiderruflich löschen"):
                supabase.table("gescannte_heizkoerper_sap").delete().eq("id", int(loesch_id)).execute()
                st.success(f"Eintrag #{loesch_id} gelöscht.")
                st.rerun()
    else:
        st.info("Die Cloud-Datenbank ist noch leer. Erfasse deinen ersten Heizkörper auf dem Handy!")

with tab_sap:
    st.subheader("🔗 SAP Business One Verortungs-Import")
    sap_csv = st.file_uploader("SAP Equipment-Export (CSV mit Semikolon) hochladen", type=["csv"])
    if sap_csv:
        st.session_state["sap_liste"] = lade_sap_demo_oder_csv(sap_csv)
        st.success(f"✅ {len(st.session_state['sap_liste'])} Verortungen geladen!")
