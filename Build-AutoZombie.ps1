$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$pythonPath = '.\.venv\Scripts\python.exe'

if (-not (Test-Path -LiteralPath $pythonPath)) {
    & .\Setup-AutoZombie.ps1
}

& $pythonPath -c 'import tkinter; tkinter.Tcl()'
if ($LASTEXITCODE -ne 0) { throw 'The build requires a working Python installation with Tkinter.' }

& $pythonPath -m pip install 'PyInstaller==6.22.3'
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller installation failed.' }

& $pythonPath -m PyInstaller --noconfirm --onefile --hide-console hide-early --noupx `
    --name AutoZombie --paths . --specpath build --workpath build/windows --distpath dist `
    --add-data "${PSScriptRoot}\assets:assets" --add-data "${PSScriptRoot}\configs:configs" autozombie/__main__.py
if ($LASTEXITCODE -ne 0) { throw 'AutoZombie packaging failed.' }

Write-Host 'Ready. Open dist\AutoZombie.exe.'
