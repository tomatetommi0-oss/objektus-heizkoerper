import pandas as pd

def lade_sap_demo_oder_csv(csv_datei=None) -> list[dict]:
    """Lädt eine SAP Business One Equipment-CSV oder erzeugt die 3-Häuser-WEG-Testliegenschaft."""
    if csv_datei is not None:
        df = pd.read_csv(csv_datei, sep=";", dtype=str).fillna("")
        eintraege = []
        for _, r in df.iterrows():
            eintraege.append({
                "sap_equipment_id": r.get("Equipment", r.get("sap_equipment_id", "")),
                "liegenschafts_nr": r.get("Liegenschaft", r.get("liegenschafts_nr", "LG-SAP")),
                "objekt_nr": r.get("Objekt", r.get("objekt_nr", "Haus A")),
                "strasse_hausnr": r.get("Strasse", r.get("strasse_hausnr", "")),
                "plz_ort": r.get("Ort", r.get("plz_ort", "")),
                "nutzeinheit_whg": r.get("Wohnung", r.get("nutzeinheit_whg", "")),
                "etage_geschoss": r.get("Etage", r.get("etage_geschoss", "EG")),
                "raum_bezeichnung": r.get("Raum", r.get("raum_bezeichnung", "Wohnzimmer")),
                "lage_im_raum": r.get("Lage", r.get("lage_im_raum", "Fenster mitte")),
                "qm_raum": float(str(r.get("Flaeche", r.get("qm_raum", "18.0"))).replace(",", ".") or 18.0),
                "hkv_hersteller": r.get("HKV_Hersteller", r.get("hkv_hersteller", "Qundis")),
                "quelle": "SAP B1 Import"
            })
        return eintraege

    # REALISTISCHES WEG-TESTOBJEKT: 3 Häuser, je 10 Nutzeinheiten (Keller, Treppenhaus, 8 Wohnungen)
    daten = []
    haeuser = [
        ("Haus A", "Barmbeker Straße 45"),
        ("Haus B", "Barmbeker Straße 47"),
        ("Haus C", "Barmbeker Straße 49"),
    ]
    nachnamen = ["Müller", "Schmidt", "Weber", "Meyer", "Wagner", "Becker", "Schulz", "Hoffmann"]

    eq_counter = 1001
    for h_idx, (haus_name, strasse) in enumerate(haeuser):
        # 1. Nutzeinheit: Keller
        daten.append({
            "sap_equipment_id": f"EQ-{eq_counter}", "liegenschafts_nr": "WEG-TEST-01",
            "objekt_nr": haus_name, "strasse_hausnr": strasse, "plz_ort": "22303 Hamburg",
            "nutzeinheit_whg": "00 - Keller / Allgemein", "etage_geschoss": "KG / Keller",
            "raum_bezeichnung": "Keller", "lage_im_raum": "Innenwand",
            "qm_raum": 25.0, "hkv_hersteller": "Qundis", "quelle": "SAP B1 Vorgabe"
        })
        eq_counter += 1

        # 2. Nutzeinheit: Treppenhaus
        daten.append({
            "sap_equipment_id": f"EQ-{eq_counter}", "liegenschafts_nr": "WEG-TEST-01",
            "objekt_nr": haus_name, "strasse_hausnr": strasse, "plz_ort": "22303 Hamburg",
            "nutzeinheit_whg": "00 - Treppenhaus", "etage_geschoss": "EG",
            "raum_bezeichnung": "Flur / Diele", "lage_im_raum": "Außenwand",
            "qm_raum": 15.0, "hkv_hersteller": "Qundis", "quelle": "SAP B1 Vorgabe"
        })
        eq_counter += 1

        # 3. bis 10. Nutzeinheit: 8 Wohnungen (EG bis 3. OG, je links & rechts)
        etagen = ["EG", "EG", "1. OG", "1. OG", "2. OG", "2. OG", "3. OG", "3. OG"]
        seiten = ["links", "rechts"] * 4
        for w_idx in range(8):
            whg_nr = f"Whg. {w_idx + 1:02d} ({etagen[w_idx]} {seiten[w_idx]}) - {nachnamen[(w_idx + h_idx) % len(nachnamen)]}"
            standard_raeume = [
                ("Wohnzimmer", "Fenster mitte", 22.5),
                ("Schlafzimmer", "Fenster links", 15.0),
                ("Küche", "Fenster rechts", 10.5),
                ("Badezimmer", "Innenwand", 6.5),
            ]
            for raum, lage, qm in standard_raeume:
                daten.append({
                    "sap_equipment_id": f"EQ-{eq_counter}", "liegenschafts_nr": "WEG-TEST-01",
                    "objekt_nr": haus_name, "strasse_hausnr": strasse, "plz_ort": "22303 Hamburg",
                    "nutzeinheit_whg": whg_nr, "etage_geschoss": etagen[w_idx],
                    "raum_bezeichnung": raum, "lage_im_raum": lage,
                    "qm_raum": qm, "hkv_hersteller": "Qundis", "quelle": "SAP B1 Vorgabe"
                })
                eq_counter += 1

    return daten
