Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "  objektus | 1-Klick-Installation auf neuem Windows-PC" -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

# 1. Python & Git pruefen / automatisch via winget installieren
if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
    Write-Host "1/4 Installiere Python 3..." -ForegroundColor Yellow
    winget install --id Python.Python.3.12 -e --source winget --accept-package-agreements --accept-source-agreements
}
if (-not (Get-Command git -ErrorAction SilentlyContinue) -and -not (Test-Path "C:\Program Files\Git\cmd\git.exe")) {
    Write-Host "2/4 Installiere Git..." -ForegroundColor Yellow
    winget install --id Git.Git -e --source winget --accept-package-agreements --accept-source-agreements
}
if (Test-Path "C:\Program Files\Git\cmd") { $env:Path += ";C:\Program Files\Git\cmd" }

# 2. Alle Python-Pakete installieren
Write-Host "3/4 Installiere alle Python-Bibliotheken..." -ForegroundColor Yellow
py -m pip install --upgrade pip
py -m pip install streamlit google-genai pandas pillow pydantic fpdf2 openpyxl requests

# 3. Lokale Secrets aus .env pruefen / anlegen
if (-not (Test-Path ".streamlit\secrets.toml") -and (Test-Path ".env")) {
    New-Item -ItemType Directory -Force -Path ".streamlit" | Out-Null
    $gem = ""; $supUrl = "https://supabase.co"; $supKey = ""
    Get-Content ".env" | ForEach-Object {
        if ($_ -match '^GEMINI_API_KEY=(.+)') { $gem = $matches[1].Trim('"').Trim() }
        if ($_ -match '^SUPABASE_URL=(.+)' -and $matches[1] -match 'tlklzorrsbpeozvbhiva') { $supUrl = $matches[1].Trim('"').Trim() }
        if ($_ -match '^SUPABASE_KEY=(.+)' -and $matches[1] -notmatch '^AQ\.') { $supKey = $matches[1].Trim('"').Trim() }
        if ($_ -match '^GITHUB_TOKEN=(sb_publishable_.+)' -and -not $supKey) { $supKey = $matches[1].Trim('"').Trim() }
    }
    $toml = "GEMINI_API_KEY = `"$gem`"`nSUPABASE_URL = `"$supUrl`"`nSUPABASE_KEY = `"$supKey`"`n"
    [System.IO.File]::WriteAllText(".streamlit\secrets.toml", $toml, [System.Text.UTF8Encoding]::new($false))
}

# 4. System-Check & App-Start
Write-Host "4/4 Pruefe Dateien & starte objektus-App..." -ForegroundColor Green
py -m py_compile app.py ki_motor.py
if ($?) {
    Write-Host "ALLES BEREIT! Oeffne objektus-App im Browser..." -ForegroundColor Green
    py -m streamlit run app.py
} else {
    Write-Host "Bitte Fehlermeldung oben pruefen." -ForegroundColor Red
}