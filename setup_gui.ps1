Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[System.Windows.Forms.Application]::EnableVisualStyles()

$form = New-Object System.Windows.Forms.Form
$form.Text = "objektus Setup-Assistent - SAP Business One Aussendienst"
$form.Size = New-Object System.Drawing.Size(780, 620)
$form.StartPosition = "CenterScreen"
$form.FormBorderStyle = "FixedDialog"
$form.MaximizeBox = $false
$form.BackColor = [System.Drawing.Color]::FromArgb(244, 247, 251)

$header = New-Object System.Windows.Forms.Panel
$header.Size = New-Object System.Drawing.Size(780, 74)
$header.BackColor = [System.Drawing.Color]::FromArgb(24, 56, 104)
$form.Controls.Add($header)

$lblTitle = New-Object System.Windows.Forms.Label
$lblTitle.Text = "objektus | Installations-Assistent & System-Handbuch"
$lblTitle.ForeColor = [System.Drawing.Color]::White
$lblTitle.Font = New-Object System.Drawing.Font("Segoe UI", 15, [System.Drawing.FontStyle]::Bold)
$lblTitle.Location = New-Object System.Drawing.Point(20, 12)
$lblTitle.AutoSize = $true
$header.Controls.Add($lblTitle)

$lblSub = New-Object System.Windows.Forms.Label
$lblSub.Text = "Heizkostenverteiler · Wasserzaehler · Waermezaehler · Rauchwarnmelder · SAP B1 Sync"
$lblSub.ForeColor = [System.Drawing.Color]::FromArgb(215, 228, 245)
$lblSub.Font = New-Object System.Drawing.Font("Segoe UI", 9.5)
$lblSub.Location = New-Object System.Drawing.Point(22, 43)
$lblSub.AutoSize = $true
$header.Controls.Add($lblSub)

$tabs = New-Object System.Windows.Forms.TabControl
$tabs.Location = New-Object System.Drawing.Point(20, 88)
$tabs.Size = New-Object System.Drawing.Size(725, 360)
$tabs.Font = New-Object System.Drawing.Font("Segoe UI", 9.5)
$form.Controls.Add($tabs)

$tabHandbuch = New-Object System.Windows.Forms.TabPage
$tabHandbuch.Text = "1. System-Handbuch & Funktionsuebersicht"
$tabs.TabPages.Add($tabHandbuch)

$txtHandbuch = New-Object System.Windows.Forms.TextBox
$txtHandbuch.Multiline = $true
$txtHandbuch.ReadOnly = $true
$txtHandbuch.ScrollBars = "Vertical"
$txtHandbuch.Dock = "Fill"
$txtHandbuch.BackColor = [System.Drawing.Color]::White
$txtHandbuch.Font = New-Object System.Drawing.Font("Segoe UI", 9.5)
$txtHandbuch.Text = @"
WILLKOMMEN BEI OBJEKTUS - SAP BUSINESS ONE AUSSENDIENST-SYSTEM
============================================================

1. FUNKTIONSUMFANG VOR ORT (MONTEUR-APP):
- SAP-Serviceabruf-Steuerung: Tages-Liegenschafts-Bloecke -> Haus -> Nutzereinheiten (NE) mit Geschoss/Lage -> Gangfolge & Quadratmeter-Flaechenberechnung (m2).
- Alle 4 Geraetesparten integriert:
  * Heizkostenverteiler (HKV): Engelmann, Sontex, Qundis, Allmess (DIN EN 442 / DIN EN 834)
  * Wasserzaehler (KW/WW): Engelmann, Sontex, Lorenz, Wassergeraete, Zenner (MessEG / MessEV)
  * Waermezaehler (WMZ): Engelmann, Sontex, Zenner (DIN EN 1434)
  * Rauchwarnmelder (RWM): Ei Electronics, Zenner, Hager, Sontex, Lupus, FireAngel (DIN 14676)
- Praxisschutz: Zwei-Wege-Auswahl (Vorhandene SAP-Daten uebernehmen vs. neu aufnehmen), Pflicht-Kamerascan fuer Seriennummern, Fotokomprimierung auf max. 280 KB, Fehltermin-Dokumentation & Baubehinderungsanzeige.

2. BUERO-ZENTRALE, DATENBANK & ONLINE-SCHNITTSTELLEN:
- 6.619 gepruefte Heizkoerper-Stammdaten (heizkoerper.db + Supabase Cloud) mit exakten KQ/KC-Faktoren.
- Direkter CSV-Import & Rueck-Synchronisation mit SAP Business One sowie revisionssicheres PDF-Protokoll.
- Online-Dienste: GitHub (tomatetommi0-oss/objektus-heizkoerper), Streamlit Cloud, Supabase & Google Gemini AI.
"@
$tabHandbuch.Controls.Add($txtHandbuch)
$tabRecht = New-Object System.Windows.Forms.TabPage
$tabRecht.Text = "2. AGB, Datenschutz (DSGVO) & Normen"
$tabs.TabPages.Add($tabRecht)

$txtRecht = New-Object System.Windows.Forms.TextBox
$txtRecht.Multiline = $true
$txtRecht.ReadOnly = $true
$txtRecht.ScrollBars = "Vertical"
$txtRecht.Dock = "Fill"
$txtRecht.BackColor = [System.Drawing.Color]::White
$txtRecht.Font = New-Object System.Drawing.Font("Segoe UI", 9.5)
$txtRecht.Text = @"
ALLGEMEINE GESCHAEFTSBEDINGUNGEN (AGB) & DATENSCHUTZ-GRUNDVERORDNUNG (DSGVO)
==========================================================================

1. DATENSCHUTZ & DSGVO (ART. 5, 6 UND 28 DSGVO):
- Zweckbindung: Die Erfassung von Nutzereinheiten, Geraetenummern, Zaehlerstaenden sowie Klingelschild-Nachweisen bei Fehlterminen erfolgt ausschliesslich zur gesetzlichen Verbrauchsabrechnung und Rauchwarnmelder-Wartung.
- Datensparsamkeit & Bildschutz: Geraetefotos werden lokal auf max. 280 KB komprimiert und dienen ausschliesslich der technischen Erkennung. Personenbezogene Hintergrundaufnahmen sind zu vermeiden.
- Verschluesselung: Alle Uebertragungen zu Supabase und SAP Business One erfolgen TLS-verschluesselt. Lokale Zugangsdaten (.env / secrets.toml) verbleiben geschuetzt im Programmordner.

2. TECHNISCHE & RECHTLICHE NORMEN (HEIZKOSTENV / MESSEG / DIN):
- Heizkostenverteiler: DIN EN 442, DIN EN 834 & HeizkostenV (KQ- und KC-Werte ohne Rundung).
- Wasser- und Waermezaehler: Eichrechtliche Vorgaben nach MessEG und MessEV.
- Rauchwarnmelder: Einbau- und Pruefpflichten nach DIN 14676 (inkl. 60-m2-Raumflaechenpruefung).
"@
$tabRecht.Controls.Add($txtRecht)

$chkAccept = New-Object System.Windows.Forms.CheckBox
$chkAccept.Text = "Ich habe das System-Handbuch, die AGB und die DSGVO-Datenschutzbestimmungen gelesen und akzeptiere diese."
$chkAccept.Location = New-Object System.Drawing.Point(20, 458)
$chkAccept.Size = New-Object System.Drawing.Size(725, 26)
$chkAccept.Font = New-Object System.Drawing.Font("Segoe UI", 9.5, [System.Drawing.FontStyle]::Bold)
$chkAccept.ForeColor = [System.Drawing.Color]::FromArgb(24, 56, 104)
$form.Controls.Add($chkAccept)

$progress = New-Object System.Windows.Forms.ProgressBar
$progress.Location = New-Object System.Drawing.Point(20, 492)
$progress.Size = New-Object System.Drawing.Size(725, 22)
$form.Controls.Add($progress)

$lblStatus = New-Object System.Windows.Forms.Label
$lblStatus.Text = "Bereit. Bitte oben AGB & DSGVO akzeptieren und auf 'Jetzt installieren >' klicken."
$lblStatus.Location = New-Object System.Drawing.Point(20, 520)
$lblStatus.Size = New-Object System.Drawing.Size(480, 35)
$lblStatus.Font = New-Object System.Drawing.Font("Segoe UI", 9)
$form.Controls.Add($lblStatus)
$btnInstall = New-Object System.Windows.Forms.Button
$btnInstall.Text = "Jetzt installieren >"
$btnInstall.Location = New-Object System.Drawing.Point(515, 522)
$btnInstall.Size = New-Object System.Drawing.Size(135, 36)
$btnInstall.BackColor = [System.Drawing.Color]::FromArgb(24, 56, 104)
$btnInstall.ForeColor = [System.Drawing.Color]::White
$btnInstall.Font = New-Object System.Drawing.Font("Segoe UI", 9.5, [System.Drawing.FontStyle]::Bold)
$btnInstall.Enabled = $false
$form.Controls.Add($btnInstall)

$btnClose = New-Object System.Windows.Forms.Button
$btnClose.Text = "Schliessen"
$btnClose.Location = New-Object System.Drawing.Point(658, 522)
$btnClose.Size = New-Object System.Drawing.Size(87, 36)
$form.Controls.Add($btnClose)

$chkAccept.Add_CheckedChanged({ $btnInstall.Enabled = $chkAccept.Checked })
$btnClose.Add_Click({ $form.Close() })

$btnInstall.Add_Click({
    $btnInstall.Enabled = $false
    $chkAccept.Enabled = $false
    $ordner = Split-Path -Parent $MyInvocation.MyCommand.Path
    Set-Location $ordner

    $lblStatus.Text = "Schritt 1/4: Pruefe Python & Git..."
    $progress.Value = 25
    $form.Refresh()
    if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
        Start-Process "winget" -ArgumentList "install --id Python.Python.3.12 -e --source winget --accept-package-agreements --accept-source-agreements" -Wait -WindowStyle Hidden
    }
    if (-not (Get-Command git -ErrorAction SilentlyContinue) -and -not (Test-Path "C:\Program Files\Git\cmd\git.exe")) {
        Start-Process "winget" -ArgumentList "install --id Git.Git -e --source winget --accept-package-agreements --accept-source-agreements" -Wait -WindowStyle Hidden
    }

    $lblStatus.Text = "Schritt 2/4: Installiere alle objektus-Bibliotheken..."
    $progress.Value = 60
    $form.Refresh()
    Start-Process "py" -ArgumentList "-m pip install --upgrade pip streamlit google-genai pandas pillow pydantic fpdf2 openpyxl requests" -Wait -WindowStyle Hidden

    $lblStatus.Text = "Schritt 3/4: Erstelle Desktop-Verknuepfung..."
    $progress.Value = 90
    $form.Refresh()
    $wsh = New-Object -ComObject WScript.Shell
    $desktop = [Environment]::GetFolderPath("Desktop")
    $lnk = $wsh.CreateShortcut("$desktop\objektus Aussendienst.lnk")
    $lnk.TargetPath = "cmd.exe"
    $lnk.Arguments = "/c cd /d `"$ordner`" && py -m streamlit run app.py"
    $lnk.WorkingDirectory = $ordner
    $lnk.Save()

    $progress.Value = 100
    $lblStatus.Text = "Installation abgeschlossen!"
    $form.Refresh()
    [System.Windows.Forms.MessageBox]::Show("Installation abgeschlossen! Desktop-Icon 'objektus Aussendienst' wurde angelegt.", "objektus Setup", [System.Windows.Forms.MessageBoxButtons]::OK, [System.Windows.Forms.MessageBoxIcon]::Information) | Out-Null
    Start-Process "cmd.exe" -ArgumentList "/c cd /d `"$ordner`" && py -m streamlit run app.py"
    $form.Close()
})

[void]$form.ShowDialog()