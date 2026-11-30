$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "  Team 17 - P13 Vending Machine FSM Agent (Gemini Runner)" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host ""

if (-not $env:GEMINI_API_KEY) {
    $sec = Read-Host "Paste your Gemini API key (characters hidden for safety)" -AsSecureString
    $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)
    try {
        $env:GEMINI_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringAuto($bstr).Trim()
    } finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
    }
}

if (-not $env:GEMINI_API_KEY) {
    Write-Host "[ERROR] No API key entered." -ForegroundColor Red
    Read-Host "Press Enter to close"
    exit 1
}

$py = "C:\Users\sadashiv\AppData\Local\Python\bin\python3.exe"
Write-Host ""
Write-Host "[1/2] Running 30 live trials (10 tasks x 3 runs)..." -ForegroundColor Yellow
& $py run_all.py benchmark --provider gemini --model gemini-2.5-flash --runs 3
if ($LASTEXITCODE -ne 0) {
    Write-Host ""
    Write-Host "[ERROR] Benchmark failed. Check the message above." -ForegroundColor Red
    Read-Host "Press Enter to close"
    exit $LASTEXITCODE
}

Write-Host ""
Write-Host "[2/2] Updating IEEE Paper PDF and Presentation Slides with live results..." -ForegroundColor Yellow
& $py -m src.build_docs

Write-Host ""
Write-Host "============================================================" -ForegroundColor Green
Write-Host "  DONE! Updated paper\P13_IEEE_Conference_Paper.pdf," -ForegroundColor Green
Write-Host "  docs\07_final_presentation.pdf, and results\live_experiments\" -ForegroundColor Green
Write-Host "============================================================" -ForegroundColor Green
Read-Host "Press Enter to close"
