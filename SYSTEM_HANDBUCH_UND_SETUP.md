# 🏢 objektus | Gesamtsystem-Handbuch & Installation auf neuem Laptop

## 1. Was das System leistet (Gesamtübersicht)
- **Live-Web- & Smartphone-App (`app.py` + `ki_motor.py`):**
  - Direkte Anbindung an **SAP Business One Serviceabrufe** (Tages-Liegenschafts-Blöcke ➔ Haus-Dropdown ➔ Nutzereinheiten-Dropdown mit Geschoss/Lage ➔ Gangfolge & Raumflächen in m²).
  - **4 Gerätesparten** mit technischen SVG-Piktogrammen: **Heizkostenverteiler (HKV)**, **Wasserzähler (KW/WW)**, **Wärmezähler (WMZ)** und **Rauchwarnmelder (RWM)**.
  - **Zugelassene Hersteller:** Engelmann, Sontex, Lorenz, Wassergeräte, Zenner, Qundis, Allmess, Ei Electronics, Hager, Lupus, FireAngel.
  - **Rechtssicherheit & Praxisschutz:** Zwei-Wege-Auswahl (*Vorhandene SAP-Daten übernehmen* vs. *Heizkörper neu aufnehmen*), Pflicht-Seriennummern-Scan per Kamera, automatische Fotokomprimierung auf max. **280 KB**, Fehltermin-Dokumentation mit Klingelschild-Prüfung, Baubehinderungsanzeige und DIN-EN-834 / DIN-14676 / MessEG-Prüfung.
  - **Büro-Zentrale:** SAP-B1-Import/Rück-Synchronisation (CSV) und revisionssicheres PDF-Verortungsprotokoll.
- **Rechtssichere Datenbank (`heizkoerper.db` + Supabase Cloud):**
  - **6.619 geprüfte Heizkörper-Datensätze** nach DIN EN 442/834, HeizkostenV, MessEG/MessEV und BGB mit exakten $K_Q$- und $K_C$-Faktoren sowie **158 Original-Hersteller-PDFs** als Belegarchiv.
- **Autonomes Nacht- & Qualitäts-Team (`ober_dirigent.py`):**
  - `pdf_sammler.py` & `pdf_ausleser.py` (Hersteller-Kataloge sammeln & auslesen)
  - `qualitaets_waechter.py` (Fachingenieur- & Rechtsanwalts-Prüfung + 20-€-Kostenschutz)
  - `katalog_import.py` & `db_zu_excel.py` (Import in SQLite & Excel-Export `Heizkoerper_Datenbank_Export.xlsx`)

---

## 2. Wichtige Online-Konten & URLs
1. **GitHub Repository (Code & Cloud-Sync):** `https://github.com`
2. **Streamlit Cloud (Smartphone- & Browser-App):** Verbunden mit dem GitHub-Repo (`main` -> `app.py`)
3. **Supabase Datenbank (Cloud-Speicher):** Projekt `tlklzorrsbpeozvbhiva` (`https://supabase.co`)
4. **Google AI Studio (Gemini Vision & OCR):** API-Key in `.env` und `.streamlit/secrets.toml`

---

## 3. So installierst du alles auf einem NEUEN Windows-Laptop (in 60 Sekunden)
1. **Ordner kopieren:** Kopiere den kompletten Ordner **`Heizkoerper-KI`** (inklusive `.env`, `.streamlit/secrets.toml`, `heizkoerper.db`, `app.py`, `ki_motor.py` und `INSTALL_AUF_NEUEM_LAPTOP.ps1`) auf den neuen Laptop (z. B. per USB-Stick oder OneDrive).
2. **1-Klick-Installer starten:**
   - Öffne den Ordner `Heizkoerper-KI` auf dem neuen Laptop.
   - Klicke mit der **rechten Maustaste** auf **`INSTALL_AUF_NEUEM_LAPTOP.ps1`** ➔ **„Mit PowerShell ausführen“** (oder führe im Terminal `powershell -ExecutionPolicy Bypass -File .\INSTALL_AUF_NEUEM_LAPTOP.ps1` aus).
3. **Fertig:** Das Skript installiert automatisch **Python**, **Git**, alle benötigten Python-Bibliotheken (`streamlit`, `google-genai`, `pandas`, `pillow`, `pydantic`, `fpdf2`, `openpyxl`), prüft alle Zugangsdaten und startet die App sofort!