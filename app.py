from datetime import datetime
import pandas as pd
import streamlit as st
from supabase import create_client
from ki_motor import (
    bild_optimieren, agent_1_vision, agent_2_geometer,
    agent_3_katalog_pruefung, berechne_neuen_heizkoerper_werte,
    agent_klingelschild_pruefung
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
<style>
div.stButton > button[kind="primary"] {
    background-color: #183868 !important;
    border-color: #183868 !important;
    color: #FFFFFF !important;
}
div.stButton > button[kind="primary"]:hover {
    background-color: #244F8F !important;
    border-color: #244F8F !important;
    color: #FFFFFF !important;
}
</style>
<div style="display: flex; align-items: center; gap: 16px; margin-bottom: 10px; padding-top: 6px;">
    <svg width="52" height="52" viewBox="0 0 100 100" fill="none" xmlns="http://w3.org">
        <path d="M 55 10 A 40 40 0 0 0 10 50" stroke="#183868" stroke-width="6.5" stroke-linecap="butt"/>
        <path d="M 10 50 A 40 40 0 0 0 55 90" stroke="#D9414E" stroke-width="6.5" stroke-linecap="butt"/>
        <path d="M 52 22 A 28 28 0 0 0 22 50" stroke="#53B7D8" stroke-width="6.5" stroke-linecap="butt"/>
        <path d="M 22 50 A 28 28 0 0 0 52 78" stroke="#183868" stroke-width="6.5" stroke-linecap="butt"/>
    </svg>
    <div>
        <h1 style="margin: 0; font-size: 1.85rem; font-weight: 700; color: #183868; letter-spacing: -0.5px; line-height: 1.1;">Heizkörper- & HKV-Erfassung</h1>
        <span style="font-size: 0.85rem; color: #5A6A7E;">WEG-Struktur • Monteur & Büro-Zentrale • DIN EN 834</span>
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
    with st.container(border=True):
        st.markdown("### 1️⃣ Liegenschaft (SAP-Vorgabe)")
        liegenschaften = sorted(list(set(
            f"{e['liegenschafts_nr']} | {e['strasse_hausnr']}, {e['plz_ort']}"
            for e in sap_eintraege
        )))
        wahl_lg = st.selectbox("Liegenschaft wählen", liegenschaften, label_visibility="collapsed")
        lg_nr_aktiv = wahl_lg.split(" | ")[0]
        lg_eintraege = [e for e in sap_eintraege if e["liegenschafts_nr"] == lg_nr_aktiv]

    with st.container(border=True):
        st.markdown("### 2️⃣ Häuser in dieser Liegenschaft (SAP-Vorgabe)")
        haeuser_liste = sorted(list(set(e["objekt_nr"] for e in lg_eintraege)))
        if "aktives_haus" not in st.session_state or st.session_state["aktives_haus"] not in haeuser_liste:
            st.session_state["aktives_haus"] = haeuser_liste[0]

        # Alle Häuser mit ihrer Hausnummer auf einen Blick anzeigen
        cols_h = st.columns(min(len(haeuser_liste), 3))
        for idx, h_name in enumerate(haeuser_liste):
            h_adresse = next((e["strasse_hausnr"] for e in lg_eintraege if e["objekt_nr"] == h_name), "")
            art = "primary" if st.session_state["aktives_haus"] == h_name else "secondary"
            if cols_h[idx % 3].button(f"🏢 {h_name}\n({h_adresse})", key=f"h_btn_{h_name}", type=art, use_container_width=True):
                st.session_state["aktives_haus"] = h_name
                st.session_state["checkliste_offen"] = False
                st.rerun()

        wahl_haus = st.session_state["aktives_haus"]
        haus_eintraege = [e for e in lg_eintraege if e["objekt_nr"] == wahl_haus]

    with st.container(border=True):
        st.markdown("### 3️⃣ Wohnungs-Ebene (Komplett-Struktur)")
        abgeschlossene_whg = st.session_state.get("abgeschlossene_wohnungen", set())
        nicht_angetroffen_whg = st.session_state.get("nicht_angetroffen_wohnungen", set())

        if haus_eintraege:
            whg_liste = sorted(list(set(e["nutzeinheit_whg"] for e in haus_eintraege)))
            if "aktive_whg" not in st.session_state or st.session_state["aktive_whg"] not in whg_liste + ["NEU"]:
                st.session_state["aktive_whg"] = whg_liste[0]

            for w_name in whg_liste:
                if w_name in abgeschlossene_whg:
                    status_label = f"✅  {w_name} — Abgeschlossen"
                elif w_name in nicht_angetroffen_whg:
                    status_label = f"❌  {w_name} — Nicht angetroffen"
                else:
                    status_label = f"🟡  {w_name} — Offen"

                ist_aktiv = st.session_state["aktive_whg"] == w_name
                if st.button(status_label, key=f"w_btn_{w_name}", type="primary" if ist_aktiv else "secondary", use_container_width=True):
                    st.session_state["aktive_whg"] = w_name
                    st.session_state["checkliste_offen"] = False
                    st.rerun()

            if st.button("➕ Neue Wohnung in diesem Haus anlegen", key="w_btn_neu", use_container_width=True):
                st.session_state["aktive_whg"] = "NEU"
                st.rerun()

            if st.session_state["aktive_whg"] == "NEU":
                wahl_whg = st.text_input("Neue Wohnung / Nutzername", placeholder="z.B. Whg. 05 – Schmidt")
                whg_geraete = []
                basis_info = dict(haus_eintraege[0])
                basis_info["nutzeinheit_whg"] = wahl_whg
            else:
                wahl_whg = st.session_state["aktive_whg"]
                whg_geraete = [e for e in haus_eintraege if e["nutzeinheit_whg"] == wahl_whg]
                basis_info = whg_geraete[0]
        else:
            wahl_whg = st.text_input("Wohnung / Nutzername", placeholder="z.B. Whg. 01 – Müller")
            whg_geraete = []
            basis_info = {
                "liegenschafts_nr": lg_nr_neu if wahl_lg == "➕ Neue Liegenschaft anlegen" else lg_nr_aktiv,
                "objekt_nr": wahl_haus,
                "strasse_hausnr": strasse_neu if wahl_lg == "➕ Neue Liegenschaft anlegen" else lg_eintraege[0]["strasse_hausnr"],
                "plz_ort": plz_neu if wahl_lg == "➕ Neue Liegenschaft anlegen" else lg_eintraege[0]["plz_ort"],
                "nutzeinheit_whg": wahl_whg,
                "etage_geschoss": "EG",
                "hkv_hersteller": "Qundis"
            }

    st.markdown(f"### 4️⃣ Heizkörper-Checkliste für: {wahl_whg}")
    cloud_ids = set(erledigte_df["sap_equipment_id"].dropna().tolist()) if not erledigte_df.empty else set()
    erledigte_ids = cloud_ids.union(st.session_state.get("erledigte_session", set()))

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

        st.session_state["checkliste_offen"] = True
        if "letzter_scan" in st.session_state:
            del st.session_state["letzter_scan"]
        st.rerun()

                    except Exception as scan_fehler:
                        st.error(f"❌ Foto-Prüfung unterbrochen: {scan_fehler}")

            del st.session_state["letzter_scan"]
    if st.session_state["checkliste_offen"]:
        vorlage = st.session_state["aktiver_raum_datensatz"]
        st.divider()
        with st.container(border=True):
            c_head, c_close = st.columns([4, 1])
            c_head.subheader(f"📋 {vorlage.get('raum_bezeichnung', 'Raum')}")
            if c_close.button("✖"):
                st.session_state["checkliste_offen"] = False
                st.rerun()

                        bilder_dateien = st.file_uploader("📸 Foto aufnehmen (1x frontal + 1x von oben)", type=["jpg", "jpeg", "png", "webp", "heic"], accept_multiple_files=True, key="m_uploader")
            if bilder_dateien:
                if st.button("🚀 FOTO PRÜFEN", type="primary", use_container_width=True):
                    try:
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
                    except Exception as scan_fehler:
                        st.error(f"❌ Foto-Prüfung unterbrochen: {scan_fehler}")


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

    st.write("")
    if st.button("✅  DIESE WOHNUNG KOMPLETT ABSCHLIESSEN (WEG-STATUS)", use_container_width=True):
        if "abgeschlossene_wohnungen" not in st.session_state:
            st.session_state["abgeschlossene_wohnungen"] = set()
        st.session_state["abgeschlossene_wohnungen"].add(wahl_whg)
        if "nicht_angetroffen_wohnungen" in st.session_state:
            st.session_state["nicht_angetroffen_wohnungen"].discard(wahl_whg)
        st.session_state["checkliste_offen"] = False
        st.rerun()

    with st.expander("🚪 Bewohner nicht angetroffen (mit Klingelschild-Beweis)"):
        jetzt = datetime.now()
        f1, f2 = st.columns(2)
        fehl_datum = f1.date_input("Datum vor Ort", value=jetzt.date())
        fehl_zeit = f2.time_input("Uhrzeit vor Ort", value=jetzt.time())
        fehl_grund = st.selectbox(
            "Status / Grund",
            [
                "Nicht angetroffen – Benachrichtigungskarte eingeworfen",
                "Nicht angetroffen – Klingel/Briefkasten unbeschriftet",
                "Zutritt vom Bewohner verweigert",
                "Wohnung leerstehend / Baustelle"
            ]
        )
        klingel_foto = st.file_uploader("📸 Pflicht-Beweisfoto vom Klingelschild / Türschild aufnehmen", type=["jpg", "jpeg", "png"], key="klingel_uploader")
        fehl_notiz = st.text_input("Zusatz-Hinweis (optional)", key="fehl_notiz_input")

        if st.button("📌 Klingelschild prüfen & Fehltermin speichern", type="primary", use_container_width=True):
            if not klingel_foto:
                st.error("⚠️ Bitte zuerst ein Foto vom Klingelschild oder der Wohnungstür aufnehmen!")
            else:
                with st.spinner("🤖 KI prüft Beweisfoto auf Klingelschild & Name..."):
                    opt_bild = bild_optimieren(klingel_foto.getvalue())
                    pruefung = agent_klingelschild_pruefung(opt_bild)

                if not pruefung.ist_klingelschild:
                    st.error(f"❌ Kein gültiges Klingelschild erkannt: {pruefung.begruendung}")
                else:
                    zeit_text = f"{fehl_datum.strftime('%d.%m.%Y')} um {fehl_zeit.strftime('%H:%M')} Uhr"
                    beweis_info = f"Klingelschild-KI bestätigt (Name: {pruefung.erkannter_name})"
                    eintrag_fehl = {
                        "erfassungs_herkunft": "Fehltermin mit Foto-Beweis",
                        "sap_equipment_id": f"FEHL-{basis_info.get('liegenschafts_nr', 'WEG')}-{wahl_whg}",
                        "liegenschafts_nr": basis_info.get("liegenschafts_nr", ""),
                        "objekt_nr": basis_info.get("objekt_nr", wahl_haus),
                        "strasse_hausnr": basis_info.get("strasse_hausnr", ""),
                        "plz_ort": basis_info.get("plz_ort", ""),
                        "nutzeinheit_whg": wahl_whg,
                        "etage_geschoss": basis_info.get("etage_geschoss", ""),
                        "raum_bezeichnung": "GESAMTE WOHNUNG",
                        "lage_im_raum": "-",
                        "qm_raum": 0.0,
                        "watt_pro_qm": 0.0,
                        "hkv_hersteller": "-",
                        "typ": "NICHT ANGETROFFEN",
                        "bauhoehe_mm": 0, "baulaenge_mm": 0, "bautiefe_mm": 0,
                        "leistung_75_65_20": 0, "leistung_55_45_20": 0,
                        "kq_wert": 0.0, "kc_wert": 0.0, "kt_wert": 0.0, "k_ges_faktor": 0.0,
                        "anzahl_hkv": 0,
                        "montage_vorgabe": f"Vor Ort am {zeit_text}",
                        "notiz": f"{fehl_grund} | {beweis_info} | {fehl_notiz}".strip(" |"),
                        "match_prozent": 100.0,
                        "pruef_status": f"🚪 Nicht angetroffen ({zeit_text} – Schild: {pruefung.erkannter_name})"
                    }
                    try:
                        supabase.table("gescannte_heizkoerper_sap").insert(eintrag_fehl).execute()
                    except Exception as e:
                        st.error(f"Cloud-Fehler: {e}")

                    if "nicht_angetroffen_wohnungen" not in st.session_state:
                        st.session_state["nicht_angetroffen_wohnungen"] = set()
                    st.session_state["nicht_angetroffen_wohnungen"].add(wahl_whg)
                    if "abgeschlossene_wohnungen" in st.session_state:
                        st.session_state["abgeschlossene_wohnungen"].discard(wahl_whg)
                    st.rerun()
with tab_buero:
    st.subheader("💻 Büro-Zentrale: Prüffälle (< 90 %) & DIN-Bewertung")
    if st.button("🔄 Daten vom Handy neu laden", use_container_width=True):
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

        st.markdown("### 📋 Einzelübersicht aller erfassten Heizkörper (1 Zeile pro Gerät)")
        anzeige_df = df.copy()

        zeit_kandidaten = [c for c in anzeige_df.columns if any(k in c.lower() for k in ["created", "erstellt", "zeit", "time", "datum"])]
        if zeit_kandidaten:
            anzeige_df["Zeit"] = pd.to_datetime(anzeige_df[zeit_kandidaten[0]], errors="coerce").dt.strftime("%d.%m. %H:%M").fillna("-")
        else:
            anzeige_df["Zeit"] = "-"

        def kuerze_ne(text):
            t = str(text)
            t = t.replace("Whg.", "NE").replace("Wohnung", "NE")
            t = t.replace("links", "li").replace("rechts", "re")
            return t

        if "nutzeinheit_whg" in anzeige_df.columns:
            anzeige_df["Nutzeinheit"] = anzeige_df["nutzeinheit_whg"].apply(kuerze_ne)

        raum_kuerzel = {
            "Wohnzimmer": "WZ",
            "Schlafzimmer": "SLZ",
            "Kinderzimmer 1": "KIZI 1",
            "Kinderzimmer 2": "KIZI 2",
            "Küche": "KÜ",
            "Badezimmer": "BAD",
            "Gäste-WC": "WC",
            "Flur / Diele": "FLUR",
            "Arbeitszimmer": "ARB",
            "Esszimmer": "ESS",
            "Keller": "KEL",
            "Sonstiger Raum": "SONST"
        }
        if "raum_bezeichnung" in anzeige_df.columns:
            anzeige_df["Raum"] = anzeige_df["raum_bezeichnung"].replace(raum_kuerzel)

        spalten_wunsch = [
            "Zeit", "Nutzeinheit", "Raum", "typ",
            "leistung_75_65_20", "qm_raum", "kq_wert", "kc_wert", "kt_wert", "k_ges_faktor",
            "bauhoehe_mm", "baulaenge_mm", "anzahl_hkv", "pruef_status"
        ]
        vorhandene_spalten = [s for s in spalten_wunsch if s in anzeige_df.columns]
        kompakt_df = anzeige_df[vorhandene_spalten].rename(columns={
            "typ": "Typ",
            "leistung_75_65_20": "Watt",
            "qm_raum": "m²",
            "kq_wert": "KQ",
            "kc_wert": "KC",
            "kt_wert": "KT",
            "k_ges_faktor": "K-Ges",
            "bauhoehe_mm": "H (mm)",
            "baulaenge_mm": "L (mm)",
            "anzahl_hkv": "HKV",
            "pruef_status": "Status"
        })

        st.dataframe(
            kompakt_df,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Zeit": st.column_config.TextColumn("Zeit", width=85),
                "Nutzeinheit": st.column_config.TextColumn("Nutzeinheit", width=155),
                "Raum": st.column_config.TextColumn("Raum", width=55),
                "Typ": st.column_config.TextColumn("Typ", width=110),
                "Watt": st.column_config.NumberColumn("Watt", format="%d W", width=70),
                "m²": st.column_config.NumberColumn("m²", format="%.1f", width=55),
                "KQ": st.column_config.NumberColumn("KQ", format="%.4f", width=65),
                "KC": st.column_config.NumberColumn("KC", format="%.3f", width=65),
                "KT": st.column_config.NumberColumn("KT", format="%.2f", width=55),
                "K-Ges": st.column_config.NumberColumn("K-Ges", format="%.4f", width=70),
                "H (mm)": st.column_config.NumberColumn("H", format="%d", width=55),
                "L (mm)": st.column_config.NumberColumn("L", format="%d", width=55),
                "HKV": st.column_config.NumberColumn("HKV", format="%d", width=45),
                "Status": st.column_config.TextColumn("Status", width=140),
            }
        )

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

with tab_sap:
    st.subheader("🔗 SAP Business One Verortungs-Import")
    sap_csv = st.file_uploader("SAP Equipment-Export (CSV) hochladen", type=["csv"])
    if sap_csv:
        st.session_state["sap_liste"] = lade_sap_demo_oder_csv(sap_csv)
        st.success(f"✅ {len(st.session_state['sap_liste'])} Verortungen geladen!")








