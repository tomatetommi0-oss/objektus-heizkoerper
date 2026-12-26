SUPABASE_URL = "https://supabase.co"
SUPABASE_KEY = "sb_publishable_l6ftIWzsxD-PCHKt7DPhGA_RBqD6ha4"
import sqlite3
import pandas as pd
import streamlit as st
from ki_motor import bild_optimieren, agent_1_vision, agent_2_geometer, agent_3_datenbank
from sap_connector import SAPBusinessOneConnector, lade_sap_demo_oder_csv

st.set_page_config(page_title="Objektus Heizkörper-Scanner", page_icon="◐", layout="centered")

def init_scan_historie():
    conn = sqlite3.connect("heizkoerper.db")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS gescannte_heizkoerper_sap (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            zeitstempel DATETIME DEFAULT CURRENT_TIMESTAMP,
            erfassungs_herkunft TEXT,
            sap_equipment_id TEXT,
            liegenschafts_nr TEXT, objekt_nr TEXT, strasse_hausnr TEXT, plz_ort TEXT,
            nutzeinheit_whg TEXT, etage_geschoss TEXT, raum_bezeichnung TEXT, lage_im_raum TEXT,
            qm_raum REAL, watt_pro_qm REAL,
            hkv_hersteller TEXT, typ TEXT, bauhoehe_mm INTEGER, baulaenge_mm INTEGER, bautiefe_mm INTEGER,
            leistung_75_65_20 INTEGER, leistung_55_45_20 INTEGER, kq_wert REAL, kc_wert REAL,
            kt_wert REAL, k_ges_faktor REAL, anzahl_hkv INTEGER, montage_vorgabe TEXT, notiz TEXT
        )
    """)
    conn.commit()
    conn.close()

init_scan_historie()

# Objektus-Doppelbogen-Logo
st.markdown("""
<div style="display: flex; align-items: center; gap: 16px; margin-bottom: 10px; padding-top: 6px;">
    <svg width="52" height="52" viewBox="0 0 100 100" fill="none" xmlns="http://w3.org">
        <path d="M 55 10 A 40 40 0 0 0 10 50" stroke="#183868" stroke-width="6.5" stroke-linecap="butt"/>
        <path d="M 10 50 A 40 40 0 0 0 55 90" stroke="#D9414E" stroke-width="6.5" stroke-linecap="butt"/>
        <path d="M 52 22 A 28 28 0 0 0 22 50" stroke="#53B7D8" stroke-width="6.5" stroke-linecap="butt"/>
        <path d="M 22 50 A 28 28 0 0 0 52 78" stroke="#183868" stroke-width="6.5" stroke-linecap="butt"/>
    </svg>
    <div>
        <h1 style="margin: 0; font-size: 1.9rem; font-weight: 700; color: #183868; letter-spacing: -0.5px; line-height: 1.1;">Heizkörper- & HKV-Erfassung</h1>
        <span style="font-size: 0.85rem; color: #5A6A7E;">Liegenschafts-Baum • SAP Business One • DIN EN 834</span>
    </div>
</div>
""", unsafe_allow_html=True)

tab_baum, tab_zentrale, tab_sap = st.tabs([
    "🏢 1. Liegenschaft & Checkliste",
    "📊 2. Gesamt-Auswertung",
    "🔗 3. SAP B1 Sync"
])

if "sap_liste" not in st.session_state:
    st.session_state["sap_liste"] = lade_sap_demo_oder_csv()
if "checkliste_offen" not in st.session_state:
    st.session_state["checkliste_offen"] = False
if "aktiver_raum_datensatz" not in st.session_state:
    st.session_state["aktiver_raum_datensatz"] = {}

with tab_baum:
    sap_eintraege = st.session_state["sap_liste"]
    conn = sqlite3.connect("heizkoerper.db")
    erledigte_df = pd.read_sql_query("SELECT * FROM gescannte_heizkoerper_sap", conn)
    conn.close()
    erledigte_ids = set(erledigte_df["sap_equipment_id"].dropna().tolist())

    # -----------------------------------------------------------------
    # EBENE 1: LIEGENSCHAFTS-HAUPTSEITE
    # -----------------------------------------------------------------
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
            c1, c2, c3 = st.columns(3)
            c1.metric("Häuser", len(set(e["objekt_nr"] for e in lg_eintraege)))
            c2.metric("Wohnungen", len(set(e["nutzeinheit_whg"] for e in lg_eintraege)))
            c3.metric("SAP-Geräte", len(lg_eintraege))

    # -----------------------------------------------------------------
    # EBENE 2 & 3: HAUS & WOHNUNG (NUTZERDATEN)
    # -----------------------------------------------------------------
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
            
            # Nutzer- & Wohnungs-Steckbrief
            st.info(
                f"**Nutzer / Einheit:** {basis_info['nutzeinheit_whg']}  |  "
                f"**Geschoss:** {basis_info['etage_geschoss']}  |  "
                f"**Adresse:** {basis_info['strasse_hausnr']}, {basis_info['plz_ort']}"
            )
            
            fertig = sum(1 for g in whg_geraete if g["sap_equipment_id"] in erledigte_ids)
            st.progress(fertig / max(len(whg_geraete), 1), text=f"Checklisten-Status: {fertig} von {len(whg_geraete)} vorgegebenen Geräten erfasst")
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

    # -----------------------------------------------------------------
    # EBENE 4: RÄUME DER WOHNUNG & GROSSES PLUS (+) FÜR CHECKLISTE
    # -----------------------------------------------------------------
    st.markdown("### 4️⃣ Räume & Geräte in dieser Wohnung")
    
    # Vorgegebene Geräte aus SAP als klickbare Karten anzeigen
    for g in whg_geraete:
        ist_erledigt = g["sap_equipment_id"] in erledigte_ids
        col_text, col_btn = st.columns([3.2, 1.3])
        icon = "✅" if ist_erledigt else "⏳"
        col_text.markdown(
            f"**{icon} {g['raum_bezeichnung']}** ({g['lage_im_raum']}) — *{g['qm_raum']} m²*  \n"
            f"<span style='font-size:0.8rem; color:#666;'>Gerät-ID: {g['sap_equipment_id']} | HKV: {g['hkv_hersteller']}</span>",
            unsafe_allow_html=True
        )
        if col_btn.button("Öffnen", key=f"btn_{g['sap_equipment_id']}", use_container_width=True):
            st.session_state["aktiver_raum_datensatz"] = dict(g)
            st.session_state["checkliste_offen"] = True
            if "letzter_scan" in st.session_state:
                del st.session_state["letzter_scan"]

    st.write("")
    # DAS GROSSE PLUS (+): Öffnet die Checkliste für einen neuen Raum / zusätzlichen Heizkörper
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
    # -----------------------------------------------------------------
    # DIE GEÖFFNETE CHECKLISTE FÜR DEN HEIZKÖRPER
    # -----------------------------------------------------------------
    if st.session_state["checkliste_offen"]:
        vorlage = st.session_state["aktiver_raum_datensatz"]
        st.divider()
        with st.container(border=True):
            c_head, c_close = st.columns([4, 1])
            c_head.subheader(f"📋 Checkliste: {vorlage.get('raum_bezeichnung', 'Raum')} ({vorlage.get('sap_equipment_id', '')})")
            if c_close.button("✖ Schließen"):
                st.session_state["checkliste_offen"] = False
                st.rerun()

            r1, r2, r3 = st.columns([2, 2, 1.3])
            raeume_liste = ["Wohnzimmer", "Schlafzimmer", "Kinderzimmer 1", "Kinderzimmer 2", "Küche", "Badezimmer", "Gäste-WC", "Flur / Diele", "Arbeitszimmer", "Esszimmer", "Keller", "Sonstiger Raum"]
            r_idx = raeume_liste.index(vorlage["raum_bezeichnung"]) if vorlage.get("raum_bezeichnung") in raeume_liste else 0
            raum_bezeichnung = r1.selectbox("Raum", raeume_liste, index=r_idx)

            lagen_liste = ["Fenster links", "Fenster mitte", "Fenster rechts", "Außenwand", "Innenwand", "Nische", "Türseite"]
            l_idx = lagen_liste.index(vorlage["lage_im_raum"]) if vorlage.get("lage_im_raum") in lagen_liste else 1
            lage_im_raum = r2.selectbox("Verortung im Raum", lagen_liste, index=l_idx)

            qm_raum = r3.number_input("Fläche (m²)", min_value=1.0, max_value=500.0, value=float(vorlage.get("qm_raum", 18.0)), step=0.5, format="%.1f")

            e1, e2, e3 = st.columns(3)
            etagen_liste = ["KG / Keller", "Souterrain", "EG", "HP", "1. OG", "2. OG", "3. OG", "4. OG", "5. OG", "DG"]
            e_idx = etagen_liste.index(vorlage["etage_geschoss"]) if vorlage.get("etage_geschoss") in etagen_liste else 2
            etage_geschoss = e1.selectbox("Geschoss", etagen_liste, index=e_idx)

            hkv_liste = ["Engelmann", "Qundis", "Allmess", "Neutral / DIN"]
            h_idx = hkv_liste.index(vorlage["hkv_hersteller"]) if vorlage.get("hkv_hersteller") in hkv_liste else 1
            hkv_wahl = e2.selectbox("HKV-Hersteller", hkv_liste, index=h_idx)
            sap_eq_id = e3.text_input("Gerät- / SAP-ID", value=vorlage.get("sap_equipment_id", ""))

            notiz = st.text_input("Besonderheiten / Notiz (optional)", placeholder="z.B. Nische, Verkleidung, Ventil defekt")

            st.markdown("**📸 Foto-Aufnahme für KI-Erkennung (1x frontal + 1x von oben):**")
            bilder_dateien = st.file_uploader("Kamera öffnen oder Fotos wählen", accept_multiple_files=True, key="checklist_uploader")

            if bilder_dateien:
                if st.button("🤖 KI-Analyse durchführen", type="primary", use_container_width=True):
                    with st.spinner("Vision-Agent, Geometer & DIN-Datenbank arbeiten..."):
                        optimierte = [bild_optimieren(f.getvalue()) for f in bilder_dateien]
                        vision = agent_1_vision(optimierte)
                        masse = agent_2_geometer(vision)
                        daten = agent_3_datenbank(vision.typ_erkannt, masse["bauhoehe_mm"], masse["berechnete_laenge_mm"], vision.front_beschaffenheit, hkv_wahl)
                        st.session_state["letzter_scan"] = {"vision": vision, "daten": daten}

            if "letzter_scan" in st.session_state and st.session_state["letzter_scan"]["daten"]:
                vision = st.session_state["letzter_scan"]["vision"]
                daten = st.session_state["letzter_scan"]["daten"]
                watt_pro_qm = round(daten["leistung_75_65_20"] / qm_raum, 1)

                st.divider()
                if vision.hinweis_zulaessigkeit != "Unauffällig":
                    st.error(f"DIN EN 834 Hinweis: {vision.hinweis_zulaessigkeit}")

                k1, k2, k3, k4 = st.columns(4)
                k1.metric("Typ", daten["typ"])
                k2.metric("Leistung", f"{daten['leistung_75_65_20']} W")
                k3.metric("Heizlast", f"{watt_pro_qm} W/m²")
                k4.metric("K_Ges", f"{daten['k_ges_einheitsskala']}")

                f1, f2, f3, f4 = st.columns(4)
                f1.metric("KQ", f"{daten['kq_wert']}")
                f2.metric("KC", f"{daten['kc_wert_richtwert']}")
                f3.metric("KT", f"{daten['kt_wert_standard']}")
                f4.metric("HKV Stk.", f"{daten['anzahl_hkv_pflicht']}")

                st.success(f"**Montage ({hkv_wahl}):** {daten['montage_hoehe_vorgabe']} | {daten['montage_breite_vorgabe']}")

                with st.expander("🔧 Maße / KC vor dem Speichern korrigieren"):
                    st.write(f"**KI-Begründung:** {vision.begruendung} (Sicken/Glieder: {vision.sicken_anzahl})")
                    korr_h = st.number_input("Höhe (mm)", value=int(daten["bauhoehe_mm"]), step=50)
                    korr_l = st.number_input("Länge (mm)", value=int(daten["baulaenge_mm"]), step=100)
                    korr_kc = st.number_input("KC-Wert", value=float(daten["kc_wert_richtwert"]), step=0.01, format="%.3f")
                    if st.button("🔄 Neu berechnen"):
                        neu = agent_3_datenbank(daten["typ"], korr_h, korr_l, daten["profilierung"], hkv_wahl)
                        if neu:
                            neu["kc_wert_richtwert"] = korr_kc
                            neu["k_ges_einheitsskala"] = round(neu["kq_wert"] * korr_kc * neu["kt_wert_standard"], 4)
                            st.session_state["letzter_scan"]["daten"] = neu
                            st.rerun()

                if st.button("💾 Checkliste abschließen & Heizkörper speichern", type="primary", use_container_width=True):
                    conn = sqlite3.connect("heizkoerper.db")
                    conn.execute("""
                        INSERT INTO gescannte_heizkoerper_sap (
                            erfassungs_herkunft, sap_equipment_id, liegenschafts_nr, objekt_nr, strasse_hausnr, plz_ort,
                            nutzeinheit_whg, etage_geschoss, raum_bezeichnung, lage_im_raum, qm_raum, watt_pro_qm,
                            hkv_hersteller, typ, bauhoehe_mm, baulaenge_mm, bautiefe_mm,
                            leistung_75_65_20, leistung_55_45_20, kq_wert, kc_wert, kt_wert,
                            k_ges_faktor, anzahl_hkv, montage_vorgabe, notiz
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        vorlage.get("quelle", "Checkliste"), sap_eq_id,
                        vorlage.get("liegenschafts_nr", ""), vorlage.get("objekt_nr", ""),
                        vorlage.get("strasse_hausnr", ""), vorlage.get("plz_ort", ""),
                        vorlage.get("nutzeinheit_whg", ""), etage_geschoss, raum_bezeichnung, lage_im_raum,
                        qm_raum, watt_pro_qm, hkv_wahl, daten["typ"], daten["bauhoehe_mm"],
                        daten["baulaenge_mm"], daten["bautiefe_mm"], daten["leistung_75_65_20"],
                        daten["leistung_55_45_20"], daten["kq_wert"], daten["kc_wert_richtwert"],
                        daten["kt_wert_standard"], daten["k_ges_einheitsskala"], daten["anzahl_hkv_pflicht"],
                        f"{daten['montage_hoehe_vorgabe']} | {daten['montage_breite_vorgabe']}", notiz
                    ))
                    conn.commit()
                    conn.close()
                    del st.session_state["letzter_scan"]
                    st.session_state["checkliste_offen"] = False
                    st.toast("Heizkörper gespeichert & Checkliste geschlossen!", icon="✅")
                    st.rerun()

with tab_zentrale:
    st.subheader("📊 Erfasste Liegenschafts- & SAP-Daten")
    if st.button("🔄 Aktualisieren", use_container_width=True):
        st.rerun()
    conn = sqlite3.connect("heizkoerper.db")
    df = pd.read_sql_query("SELECT * FROM gescannte_heizkoerper_sap ORDER BY id DESC", conn)
    conn.close()
    if not df.empty:
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Heizkörper", f"{len(df)} Stk.")
        m2.metric("Gesamtleistung", f"{round(df['leistung_75_65_20'].sum() / 1000, 2)} kW")
        m3.metric("Erfasste Fläche", f"{round(df['qm_raum'].sum(), 1)} m²")
        m4.metric("HKV gesamt", f"{int(df['anzahl_hkv'].sum())} Stk.")
        st.dataframe(df, use_container_width=True)
        csv = df.to_csv(index=False, sep=";").encode("utf-8-sig")
        st.download_button(
            "📥 SAP Business One Import-Datei (CSV / DTW) herunterladen",
            data=csv,
            file_name="sap_b1_heizkoerper_rueckmeldung.csv",
            mime="text/csv",
            type="primary",
            use_container_width=True
        )
    else:
        st.info("Noch keine Heizkörper gespeichert.")

with tab_sap:
    st.subheader("🔗 SAP Business One Service Layer Anbindung")
    with st.container(border=True):
        sap_url = st.text_input("SAP Service Layer URL", placeholder="https://mein-sap-server:50000")
        sap_db = st.text_input("Firmen-Datenbank (CompanyDB)", placeholder="SBO_PRODUKTIV")
        sap_user = st.text_input("SAP Benutzername", placeholder="manager")
        sap_pw = st.text_input("SAP Passwort", type="password")
        if st.button("🔌 Verortungen live aus SAP B1 abrufen", type="primary"):
            connector = SAPBusinessOneConnector(sap_url, sap_db, sap_user, sap_pw)
            live_daten = connector.lade_sap_verortungen_live()
            if live_daten:
                st.session_state["sap_liste"] = live_daten
                st.success(f"✅ {len(live_daten)} Verortungen geladen!")
            else:
                st.error("Verbindung fehlgeschlagen. Prüfe URL/Zugangsdaten oder nutze den CSV-Import.")

    with st.container(border=True):
        st.subheader("📂 Alternative: SAP-Verortungsliste per CSV einlesen")
        sap_csv = st.file_uploader("SAP Equipment-Export (CSV) hochladen", type=["csv"])
        if sap_csv:
            st.session_state["sap_liste"] = lade_sap_demo_oder_csv(sap_csv)
            st.success(f"✅ {len(st.session_state['sap_liste'])} Verortungen aus CSV geladen!")
