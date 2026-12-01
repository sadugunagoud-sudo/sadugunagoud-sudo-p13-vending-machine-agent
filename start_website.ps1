$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$py = "C:\Users\sadashiv\AppData\Local\Python\bin\python3.exe"
& $py web_app.py --port 8765
