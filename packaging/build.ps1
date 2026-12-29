# Builds both release forms in a private .venv, leaving global Python alone:
#   dist\QuickResize.exe                       single file
#   dist\QuickResize-<version>-portable.zip    portable folder
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot)  # the repository root

function Invoke-Checked {
    # Exit codes decide failure. PyInstaller logs normal progress to stderr.
    $ErrorActionPreference = "Continue"
    & $args[0] $args[1..($args.Count - 1)]
    if ($LASTEXITCODE -ne 0) { throw "Failed: $args" }
}

if (-not (Test-Path .venv\Scripts\python.exe)) { Invoke-Checked py -m venv .venv }
$python = ".venv\Scripts\python.exe"
Invoke-Checked $python -m pip install --quiet --disable-pip-version-check -r requirements-dev.txt
Invoke-Checked $python -m pytest tests -q

Invoke-Checked $python -m PyInstaller --noconfirm --clean --workpath build\exe packaging\QuickResize.spec
Invoke-Checked $python -m PyInstaller --noconfirm --clean --workpath build\folder packaging\QuickResize.spec '--' --folder

$version = (Get-Content VERSION -Raw).Trim()
$folder = "dist\QuickResize"
$megabytes = (Get-ChildItem $folder -Recurse -File | Measure-Object Length -Sum).Sum / 1MB
if ($megabytes -gt 190) { throw "The app folder is $([math]::Round($megabytes)) MB, but was 162 MB in version 2026.12.28.2. Look for files a newer library brought in and leave them out in packaging\QuickResize.spec, or raise this limit." }
Copy-Item packaging\README.txt, THIRD-PARTY-NOTICES.txt $folder
$zip = "dist\QuickResize-$version-portable.zip"
if (Test-Path $zip) { Remove-Item $zip }
# The archive holds a single top-level QuickResize folder.
Compress-Archive -Path $folder -DestinationPath $zip -CompressionLevel Optimal
Write-Host "Built dist\QuickResize.exe and $zip"
