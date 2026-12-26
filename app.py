import pandas as pd
import streamlit as st
from supabase import create_client
from ki_motor import (
    bild_optimieren, agent_1_vision, agent_2_geometer,
    agent_3_katalog_pruefung, berechne_neuen_heizkoerper_werte
)
from sap_connector import lade_sap_demo_oder_csv
from pdf_bericht import erstelle_weg_protokoll_pdf

PROJEKT_ID = "tlklzorrsbpeozvbhiva"
SUPABASE_URL = f"https://{PROJEKT_ID}.supabase.co"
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
        <span style="font-size: 0.85rem; color: #5A6A7E;">Monteur-Erfassung & Büro-Zentrale • DIN EN 834</span>
    </div>
</div>
""", unsafe_allow_html=True)

tab_monteur, tab_buero, tab_sap = st.tabs([
    "📱 1. Monteur vor Ort (Handy)",
    "💻 2. Büro-Zentrale & Freigabe (Laptop)",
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
        st.error(f"Supabase-Fehler: {e}")
        return pd.DataFrame()

with tab_monteur:
    sap_eintraege = st.session_state["sap_liste"]
    erledigte_df = lade_cloud_daten()
    cloud_ids = set(erledigte_df["sap_equipment_id"].dropna().tolist()) if not erledigte_df.empty else set()
    erledigte_ids = cloud_ids.union(st.session_state.get("erledigte_session", set()))

    erledigte_df = lade_cloud_daten()
    cloud_ids = set(erledigte_df["sap_equipment_id"].dropna().tolist()) if not erledigte_df.empty else set()
    with st.container(border=True):
        st.markdown("### 1️⃣ Liegenschaft & Wohnung")
        liegenschaften = sorted(list(set(
            f"{e['liegenschafts_nr']} | {e['strasse_hausnr']}, {e['plz_ort']}"
            for e in sap_eintraege
        )))
        liegenschaften.append("➕ Neue Liegenschaft anlegen")
        wahl_lg = st.selectbox("Liegenschaft", liegenschaften)

        if wahl_lg == "➕ Neue Liegenschaft anlegen":
            lg_nr_neu = st.text_input("Liegenschafts-Nr.", value="LG-NEU-01")
            strasse_neu = st.text_input("Straße & Hausnummer", placeholder="z.B. Hauptstraße 10")
            plz_neu = st.text_input("PLZ & Ort", placeholder="z.B. 22303 Hamburg")
            wahl_haus = st.text_input("Haus / Gebäude", value="Haus A")
            wahl_whg = st.text_input("Wohnung / Nutzer", placeholder="z.B. Whg. 01 – Müller")
            whg_geraete = []
            basis_info = {
                "liegenschafts_nr": lg_nr_neu,
                "objekt_nr": wahl_haus,
                "strasse_hausnr": strasse_neu,
                "plz_ort": plz_neu,
                "nutzeinheit_whg": wahl_whg,
                "etage_geschoss": "EG",
                "hkv_hersteller": "Qundis"
            }
        else:
            lg_nr_aktiv = wahl_lg.split(" | ")[0]
            lg_eintraege = [e for e in sap_eintraege if e["liegenschafts_nr"] == lg_nr_aktiv]
            h1, h2 = st.columns(2)
            wahl_haus = h1.selectbox("Haus", sorted(list(set(e["objekt_nr"] for e in lg_eintraege))))
            haus_eintraege = [e for e in lg_eintraege if e["objekt_nr"] == wahl_haus]
            wahl_whg = h2.selectbox("Wohnung", sorted(list(set(e["nutzeinheit_whg"] for e in haus_eintraege))))
            whg_geraete = [e for e in haus_eintraege if e["nutzeinheit_whg"] == wahl_whg]
            basis_info = whg_geraete[0]

    st.markdown("### 2️⃣ Räume in dieser Wohnung")
    for g in whg_geraete:
        ist_erledigt = g["sap_equipment_id"] in erledigte_ids
        c1, c2 = st.columns([3.2, 1.3])
        c1.markdown(f"**{'✅' if ist_erledigt else '⏳'} {g['raum_bezeichnung']}** ({g['lage_im_raum']}) — *{g['qm_raum']} m²*")
        if c2.button("Öffnen", key=f"m_btn_{g['sap_equipment_id']}", use_container_width=True):
            st.session_state["aktiver_raum_datensatz"] = dict(g)
            st.session_state["checkliste_offen"] = True
            if "letzter_scan" in st.session_state:
                del st.session_state["letzter_scan"]
            st.rerun()

    if st.button("➕  NEUEN RAUM / HEIZKÖRPER ANLEGEN", type="primary", use_container_width=True):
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
        st.rerun()

    if st.session_state["checkliste_offen"]:

            vorlage = st.session_state["aktiver_raum_datensatz"]
            st.divider()
            with st.container(border=True):
                c_head, c_close = st.columns([4, 1])
                c_head.subheader(f"📋 {vorlage.get('raum_bezeichnung', 'Raum')}")
                if c_close.button("✖"):
                    st.session_state["checkliste_offen"] = False
                    st.rerun()

            bilder_dateien = st.file_uploader("📸 Foto aufnehmen (1x frontal + 1x von oben)", accept_multiple_files=True, key="m_uploader")
            if bilder_dateien:
                if st.button("🚀 FOTO PRÜFEN", type="primary", use_container_width=True):
                    with st.spinner("🤖 KI prüft Katalog-Übereinstimmung..."):
                        optimierte = [bild_optimieren(f.getvalue()) for f in bilder_dateien]
                        vision = agent_1_vision(optimierte)
                        masse = agent_2_geometer(vision)
                        daten = agent_3_katalog_pruefung(
                            vision.heizkoerper_gruppe, vision.typ_erkannt,
                            masse["bauhoehe_mm"], masse["berechnete_laenge_mm"], masse["bautiefe_mm"],
                            vision.front_beschaffenheit, vision.anzahl_lagen, vision.anzahl_konvektoren,
                            vorlage.get("hkv_hersteller", "Qundis")
                        )
                        st.session_state["letzter_scan"] = {"vision": vision, "daten": daten}
                        st.rerun()

            match_wert = 0.0
            daten = None
            vision = None
            if "letzter_scan" in st.session_state and st.session_state["letzter_scan"].get("daten"):
                vision = st.session_state["letzter_scan"]["vision"]
                daten = st.session_state["letzter_scan"]["daten"]
                match_wert = float(daten.get("match_prozent", 0.0))

                with st.container(border=True):
                    st.markdown("### 🎯 Ergebnis der Foto-Prüfung:")
                    if match_wert >= 90.0:
                        st.success(f"✅ Heizkörper gefunden ({match_wert} %): {daten['typ']} ({daten['bauhoehe_mm']} x {daten['baulaenge_mm']} mm)")
                    else:
                        st.warning(f"⚠️ Unter 90 % ({match_wert} %) – Bitte Maße unten prüfen und ans Büro senden.")

            r1, r2, r3 = st.columns([2, 2, 1.3])
            raeume_liste = ["Wohnzimmer", "Schlafzimmer", "Kinderzimmer 1", "Kinderzimmer 2", "Küche", "Badezimmer", "Gäste-WC", "Flur / Diele", "Arbeitszimmer", "Esszimmer", "Keller", "Sonstiger Raum"]
            r_idx = raeume_liste.index(vorlage["raum_bezeichnung"]) if vorlage.get("raum_bezeichnung") in raeume_liste else 0
            raum_bezeichnung = r1.selectbox("Raum", raeume_liste, index=r_idx)

            lagen_liste = ["Fenster links", "Fenster mitte", "Fenster rechts", "Außenwand", "Innenwand", "Nische", "Türseite"]
            l_idx = lagen_liste.index(vorlage["lage_im_raum"]) if vorlage.get("lage_im_raum") in lagen_liste else 1
            lage_im_raum = r2.selectbox("Lage", lagen_liste, index=l_idx)
            qm_raum = r3.number_input("Fläche m²", min_value=1.0, max_value=500.0, value=float(vorlage.get("qm_raum", 18.0)), step=0.5)

            e1, e2, e3 = st.columns(3)
            etagen_liste = ["KG / Keller", "Souterrain", "EG", "HP", "1. OG", "2. OG", "3. OG", "4. OG", "5. OG", "DG"]
            e_idx = etagen_liste.index(vorlage["etage_geschoss"]) if vorlage.get("etage_geschoss") in etagen_liste else 2
            etage_geschoss = e1.selectbox("Geschoss", etagen_liste, index=e_idx)

            hkv_liste = ["Engelmann", "Qundis", "Allmess", "Neutral / DIN"]
            h_idx = hkv_liste.index(vorlage["hkv_hersteller"]) if vorlage.get("hkv_hersteller") in hkv_liste else 1
            hkv_wahl = e2.selectbox("HKV-Gerät", hkv_liste, index=h_idx)
            sap_eq_id = e3.text_input("Gerät-ID", value=vorlage.get("sap_equipment_id", ""))

            with st.expander("📏 Exakte Heizkörper-Maße & VisualTherm-Merkmale (Pflicht bei < 90 %)", expanded=(match_wert < 90.0 and daten is not None)):
                gruppen_liste = ["Plattenheizkörper", "Stahl-Gliederradiator", "Guss-Gliederradiator", "Röhrenradiator", "Badheizkörper", "Konvektor", "Design- & Vertikalheizkörper", "Sockel- & Heizleiste"]
                def_grp = vision.heizkoerper_gruppe if (vision and vision.heizkoerper_gruppe in gruppen_liste) else "Plattenheizkörper"
                vt_gruppe = st.selectbox("VisualTherm Baugruppe", gruppen_liste, index=gruppen_liste.index(def_grp))

                m1, m2, m3 = st.columns(3)
                vt_h = m1.number_input("Bauhöhe (mm)", value=int(daten["bauhoehe_mm"]) if daten else 600, step=10)
                vt_l = m2.number_input("Baulänge (mm)", value=int(daten["baulaenge_mm"]) if daten else 1000, step=10)
                vt_t = m3.number_input("Bautiefe (mm)", value=int(daten["bautiefe_mm"]) if daten else 100, step=5)

                v1, v2, v3 = st.columns(3)
                vt_prof = v1.selectbox("Front-Profil", ["Profiliert", "Glatt"], index=0 if (not vision or vision.front_beschaffenheit == "Profiliert") else 1)
                vt_lagen = v2.number_input("Lagen / Platten / Säulen", min_value=1, max_value=6, value=int(vision.anzahl_lagen) if vision else 2)
                vt_konv = v3.number_input("Konvektorbleche", min_value=0, max_value=3, value=int(vision.anzahl_konvektoren) if vision else 2)

            notiz = st.text_input("Notiz für das Büro (optional)")

            if daten:
                if st.button("💾 AN BÜRO ÜBERMITTELN & SPEICHERN", type="primary", use_container_width=True):
                    final_daten = agent_3_katalog_pruefung(vt_gruppe, daten["typ"], vt_h, vt_l, vt_t, vt_prof, vt_lagen, vt_konv, hkv_wahl)
                    final_match = final_daten.get("match_prozent", match_wert)
                    status_text = "Freigegeben (>=90%)" if final_match >= 90.0 else "Büro-Prüfung (<90%)"

                    neuer_eintrag = {
                        "erfassungs_herkunft": vorlage.get("quelle", "Monteur-App"),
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
                        "watt_pro_qm": round(final_daten["leistung_75_65_20"] / qm_raum, 1),
                        "hkv_hersteller": hkv_wahl,
                        "typ": f"{vt_gruppe} ({vt_lagen}L/{vt_konv}K)" if final_match < 90.0 else final_daten["typ"],
                        "bauhoehe_mm": int(vt_h), "baulaenge_mm": int(vt_l), "bautiefe_mm": int(vt_t),
                        "leistung_75_65_20": int(final_daten["leistung_75_65_20"]),
                        "leistung_55_45_20": int(final_daten["leistung_55_45_20"]),
                        "kq_wert": float(final_daten["kq_wert"]),
                        "kc_wert": float(final_daten["kc_wert_richtwert"]),
                        "kt_wert": float(final_daten["kt_wert_standard"]),
                        "k_ges_faktor": float(final_daten["k_ges_einheitsskala"]),
                        "anzahl_hkv": int(final_daten["anzahl_hkv_pflicht"]),
                        "montage_vorgabe": f"{final_daten['montage_hoehe_vorgabe']} | {final_daten['montage_breite_vorgabe']}",
                        "notiz": notiz,
                        "match_prozent": float(final_match),
                        "pruef_status": status_text
                    }
                    try:
                        supabase.table("gescannte_heizkoerper_sap").insert(neuer_eintrag).execute()
                    except Exception as speicher_fehler:
                        st.error(f"❌ Cloud-Hinweis: {speicher_fehler}")

                    if "erledigte_session" not in st.session_state:
                        st.session_state["erledigte_session"] = set()
                    st.session_state["erledigte_session"].add(sap_eq_id)

                    if "letzter_scan" in st.session_state:
                        del st.session_state["letzter_scan"]
                    st.session_state["checkliste_offen"] = False
                    st.rerun()

with tab_buero:
    st.subheader("💻 Büro-Zentrale: Prüffälle (< 90 %) & DIN-Bewertung")
    if st.button("🔄 Daten vom Handy neu laden", use_container_width=True):
        st.rerun()
        st.rerun()

    df = lade_cloud_daten()
    if not df.empty:
        pruef_df = df[df["pruef_status"] == "Büro-Prüfung (<90%)"] if "pruef_status" in df.columns else pd.DataFrame()
        if not pruef_df.empty:
            st.warning(f"⚠️ **{len(pruef_df)} Heizkörper liegen unter 90 % Katalog-Übereinstimmung und warten auf menschliche Prüfung:**")
            for _, row in pruef_df.iterrows():
                with st.container(border=True):
                    st.markdown(f"**Prüffall #{row['id']}:** {row['strasse_hausnr']} | {row['nutzeinheit_whg']} – **{row['raum_bezeichnung']}** (Trefferquote: {row.get('match_prozent', 0)} %)")
                    st.write(f"Vom Monteur erfasst: **{row['typ']}** | Maße: **{row['bauhoehe_mm']} x {row['baulaenge_mm']} x {row['bautiefe_mm']} mm** | HKV: **{row['hkv_hersteller']}** | Notiz: *{row.get('notiz', '')}*")

                    b1, b2, b3, b4 = st.columns(4)
                    b_grp = b1.selectbox("Baugruppe", ["Plattenheizkörper", "Stahl-Gliederradiator", "Guss-Gliederradiator", "Röhrenradiator", "Badheizkörper", "Konvektor", "Design- & Vertikalheizkörper", "Sockel- & Heizleiste"], key=f"bg_{row['id']}")
                    b_prof = b2.selectbox("Front", ["Profiliert", "Glatt"], key=f"bp_{row['id']}")
                    b_lagen = b3.number_input("Lagen", 1, 6, 2, key=f"bl_{row['id']}")
                    b_konv = b4.number_input("Konvektoren", 0, 3, 2, key=f"bk_{row['id']}")

                    if st.button(f"✅ Neuen Heizkörper #{row['id']} anlegen, KQ/KC berechnen & freigeben", key=f"freigabe_{row['id']}", type="primary"):
                        neu_calc = berechne_neuen_heizkoerper_werte(
                            b_grp, f"{b_grp} ({b_lagen}L/{b_konv}K)",
                            int(row["bauhoehe_mm"]), int(row["baulaenge_mm"]), int(row["bautiefe_mm"]),
                            b_prof, b_lagen, b_konv, row["hkv_hersteller"]
                        )
                        supabase.table("gescannte_heizkoerper_sap").update({
                            "typ": neu_calc["typ"],
                            "leistung_75_65_20": neu_calc["leistung_75_65_20"],
                            "leistung_55_45_20": neu_calc["leistung_55_45_20"],
                            "kq_wert": neu_calc["kq_wert"],
                            "kc_wert": neu_calc["kc_wert_richtwert"],
                            "kt_wert": neu_calc["kt_wert_standard"],
                            "k_ges_faktor": neu_calc["k_ges_einheitsskala"],
                            "anzahl_hkv": neu_calc["anzahl_hkv_pflicht"],
                            "montage_vorgabe": f"{neu_calc['montage_hoehe_vorgabe']} | {neu_calc['montage_breite_vorgabe']}",
                            "pruef_status": "Manuell im Büro angelegt & freigegeben"
                        }).eq("id", int(row["id"])).execute()
                        st.success(f"Heizkörper #{row['id']} neu berechnet (KQ={neu_calc['kq_wert']}, KC={neu_calc['kc_wert_richtwert']}, K_Ges={neu_calc['k_ges_einheitsskala']}) und freigegeben!")
                        st.rerun()
        else:
            st.success("✅ Alle erfassten Heizkörper sind geprüft und freigegeben!")

        st.divider()
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Heizkörper", f"{len(df)} Stk.")
        m2.metric("Gesamtleistung", f"{round(df['leistung_75_65_20'].sum() / 1000, 2)} kW")
        m3.metric("Erfasste Fläche", f"{round(df['qm_raum'].sum(), 1)} m²")
        m4.metric("HKV gesamt", f"{int(df['anzahl_hkv'].sum())} Stk.")

        st.dataframe(df, use_container_width=True)

                csv = df.to_csv(index=False, sep=";").encode("utf-8-sig")
        st.download_button(
            "📥 SAP Business One Import-Datei (CSV) herunterladen",
            data=csv,
            file_name="sap_b1_freigegebene_heizkoerper.csv",
            mime="text/csv",
            type="primary",
            use_container_width=True
        )

        pdf_bytes = erstelle_weg_protokoll_pdf(df)
        st.download_button(
            "📄 Montageprotokoll für Heizkostenverteiler (PDF) herunterladen",
            data=pdf_bytes,
            file_name="montageprotokoll_heizkostenverteiler.pdf",
            mime="application/pdf",
            use_container_width=True
        )
    else:
        st.info("Noch keine Scans vorhanden.")

        )

    else:
        st.info("Noch keine Scans vorhanden.")

with tab_sap:
    st.subheader("🔗 SAP Business One Verortungs-Import")
    sap_csv = st.file_uploader("SAP Equipment-Export (CSV) hochladen", type=["csv"])
    if sap_csv:
        st.session_state["sap_liste"] = lade_sap_demo_oder_csv(sap_csv)
        st.success(f"✅ {len(st.session_state['sap_liste'])} Verortungen geladen!")


