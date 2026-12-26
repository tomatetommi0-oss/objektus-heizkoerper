import requests
import pandas as pd

class SAPBusinessOneConnector:
    def __init__(self, server_url: str = "", company_db: str = "", username: str = "", password: str = ""):
        self.server_url = server_url.rstrip("/")
        self.company_db = company_db
        self.username = username
        self.password = password
        self.session = requests.Session()

    def login(self) -> tuple[bool, str]:
        if not self.server_url:
            return False, "Keine SAP Server-URL hinterlegt."
        try:
            res = self.session.post(
                f"{self.server_url}/b1s/v1/Login",
                json={
                    "CompanyDB": self.company_db,
                    "UserName": self.username,
                    "Password": self.password
                },
                verify=False,
                timeout=8
            )
            if res.status_code == 200:
                return True, "Erfolgreich mit SAP Business One verbunden!"
            return False, f"SAP Login fehlgeschlagen (Code {res.status_code}): {res.text}"
        except Exception as e:
            return False, f"Verbindungsfehler zu SAP B1: {e}"

    def lade_sap_verortungen_live(self) -> list[dict]:
        ok, msg = self.login()
        if not ok:
            return []
        try:
            res = self.session.get(
                f"{self.server_url}/b1s/v1/CustomerEquipmentCards?$top=200",
                verify=False,
                timeout=10
            )
            if res.status_code != 200:
                return []
            daten = res.json().get("value", [])
            ergebnisse = []
            for item in daten:
                ergebnisse.append({
                    "sap_equipment_id": str(item.get("EquipmentCardNum", "")),
                    "liegenschafts_nr": str(item.get("CustomerCode", "")),
                    "objekt_nr": str(item.get("InternalSerialNum", "")),
                    "strasse_hausnr": str(item.get("Street", "")),
                    "plz_ort": f"{item.get('ZipCode', '')} {item.get('City', '')}".strip(),
                    "nutzeinheit_whg": str(item.get("CustomerName", "")),
                    "etage_geschoss": str(item.get("U_Etage", "EG")),
                    "raum_bezeichnung": str(item.get("U_Raum", "Wohnzimmer")),
                    "lage_im_raum": str(item.get("Location", "Fenster mitte")),
                    "qm_raum": float(item.get("U_Quadratmeter", 20.0) or 20.0),
                    "hkv_hersteller": str(item.get("U_HKV_Hersteller", "Qundis")),
                    "quelle": "SAP B1 Live"
                })
            return ergebnisse
        except Exception:
            return []

def lade_sap_demo_oder_csv(csv_datei=None) -> list[dict]:
    """Lädt SAP-Verortungen aus CSV oder liefert eine komplette Muster-Wohnung mit mehreren Heizkörpern."""
    if csv_datei is not None:
        df = pd.read_csv(csv_datei, sep=";")
        daten = df.to_dict(orient="records")
        for d in daten:
            d.setdefault("quelle", "SAP CSV")
        return daten

    # Muster-Wohnung mit 4 vorgegebenen Heizkörpern aus SAP B1 zum sofortigen Testen
    return [
        {
            "sap_equipment_id": "SAP-EQ-1001",
            "liegenschafts_nr": "LG-2026-01",
            "objekt_nr": "OBJ-A1",
            "strasse_hausnr": "Barmbeker Straße 45",
            "plz_ort": "22303 Hamburg",
            "nutzeinheit_whg": "Whg. 01 (EG links)",
            "etage_geschoss": "EG",
            "raum_bezeichnung": "Wohnzimmer",
            "lage_im_raum": "Fenster links",
            "qm_raum": 24.5,
            "hkv_hersteller": "Qundis",
            "quelle": "SAP B1 Vorgabe"
        },
        {
            "sap_equipment_id": "SAP-EQ-1002",
            "liegenschafts_nr": "LG-2026-01",
            "objekt_nr": "OBJ-A1",
            "strasse_hausnr": "Barmbeker Straße 45",
            "plz_ort": "22303 Hamburg",
            "nutzeinheit_whg": "Whg. 01 (EG links)",
            "etage_geschoss": "EG",
            "raum_bezeichnung": "Wohnzimmer",
            "lage_im_raum": "Fenster rechts",
            "qm_raum": 24.5,
            "hkv_hersteller": "Qundis",
            "quelle": "SAP B1 Vorgabe"
        },
        {
            "sap_equipment_id": "SAP-EQ-1003",
            "liegenschafts_nr": "LG-2026-01",
            "objekt_nr": "OBJ-A1",
            "strasse_hausnr": "Barmbeker Straße 45",
            "plz_ort": "22303 Hamburg",
            "nutzeinheit_whg": "Whg. 01 (EG links)",
            "etage_geschoss": "EG",
            "raum_bezeichnung": "Küche",
            "lage_im_raum": "Fenster mitte",
            "qm_raum": 11.0,
            "hkv_hersteller": "Qundis",
            "quelle": "SAP B1 Vorgabe"
        },
        {
            "sap_equipment_id": "SAP-EQ-1004",
            "liegenschafts_nr": "LG-2026-01",
            "objekt_nr": "OBJ-A1",
            "strasse_hausnr": "Barmbeker Straße 45",
            "plz_ort": "22303 Hamburg",
            "nutzeinheit_whg": "Whg. 01 (EG links)",
            "etage_geschoss": "EG",
            "raum_bezeichnung": "Badezimmer",
            "lage_im_raum": "Innenwand",
            "qm_raum": 7.5,
            "hkv_hersteller": "Qundis",
            "quelle": "SAP B1 Vorgabe"
        }
    ]
