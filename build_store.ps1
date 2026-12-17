# Crée le paquet MSIX à envoyer au Microsoft Store (Partner Center).
#
# Les trois premières valeurs se trouvent dans Partner Center, après avoir réservé le nom de l'application :
#   Gestion des produits > Identité du produit
#     Package/Identity/Name                   -> -IdentityName
#     Package/Identity/Publisher              -> -Publisher   (commence par CN=)
#     Package/Properties/PublisherDisplayName -> -PublisherDisplayName
#   -DisplayName : le nom réservé dans le Store.
#
# Exemple :
#   .\build_store.ps1 -IdentityName "12345Djizon.EditeurPDF" -Publisher "CN=ABCD1234-..." `
#                     -PublisherDisplayName "DjiZoN" -DisplayName "Éditeur PDF"
param(
  [Parameter(Mandatory = $true)][string]$IdentityName,
  [Parameter(Mandatory = $true)][string]$Publisher,
  [Parameter(Mandatory = $true)][string]$PublisherDisplayName,
  [Parameter(Mandatory = $true)][string]$DisplayName
)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$py = ".\.venv\Scripts\python.exe"

$ver = (& $py -c "import updater; print(updater.VERSION)").Trim()
$parts = $ver.Split(".") + @("0", "0", "0")
$msixVersion = "{0}.{1}.{2}.0" -f [int]$parts[0], [int]$parts[1], [int]$parts[2]  # le Store exige .0 à la fin
Write-Host "Version $ver -> paquet $msixVersion"

$makeappx = Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin\*\x64\makeappx.exe" -ErrorAction SilentlyContinue |
  Sort-Object FullName | Select-Object -Last 1
if (-not $makeappx) { throw "makeappx.exe introuvable : installez le Windows SDK." }

$root = "store\build"
if (Test-Path $root) { Remove-Item $root -Recurse -Force }
$pkg = "$root\package"
New-Item -ItemType Directory -Force $pkg | Out-Null

& $py make_icon.py | Out-Null
if ($LASTEXITCODE) { throw "make_icon.py a échoué." }
& $py store\make_store_assets.py "$pkg\Assets"
if ($LASTEXITCODE) { throw "Création des logos impossible." }

# Version « dossier » (pas un seul exe) : démarrage plus rapide, moins de fausses alertes antivirus.
$ErrorActionPreference = "Continue"
.\.venv\Scripts\pyinstaller.exe --noconfirm --clean --onedir --windowed `
  --name "EditeurPDF" --icon app.ico --add-data "app.ico;." `
  --collect-data qtawesome `
  --exclude-module PySide6.QtWebEngineCore --exclude-module PySide6.QtWebEngineWidgets `
  --exclude-module PySide6.Qt3DCore --exclude-module PySide6.QtQuick --exclude-module PySide6.QtQml `
  --exclude-module PySide6.QtMultimedia --exclude-module PySide6.QtCharts --exclude-module PySide6.QtDataVisualization `
  --exclude-module PySide6.QtPdf --exclude-module PySide6.QtNetwork --exclude-module tkinter `
  --distpath "$root\pyi" --workpath "build\store" main.py 2>&1 | ForEach-Object { "$_" } | Select-Object -Last 1
if ($LASTEXITCODE) { throw "PyInstaller a échoué." }
$ErrorActionPreference = "Stop"
Copy-Item "$root\pyi\EditeurPDF" "$pkg\EditeurPDF" -Recurse
Copy-Item LICENSE "$pkg\LICENSE.txt"

function Esc([string]$s) { [Security.SecurityElement]::Escape($s) }
$xml = [IO.File]::ReadAllText("$PSScriptRoot\store\AppxManifest.template.xml")
$xml = $xml.Replace("{{IDENTITY_NAME}}", (Esc $IdentityName)).Replace("{{PUBLISHER}}", (Esc $Publisher))
$xml = $xml.Replace("{{PUBLISHER_DISPLAY_NAME}}", (Esc $PublisherDisplayName)).Replace("{{DISPLAY_NAME}}", (Esc $DisplayName))
$xml = $xml.Replace("{{VERSION}}", $msixVersion)
[IO.File]::WriteAllText("$PSScriptRoot\$pkg\AppxManifest.xml", $xml, (New-Object Text.UTF8Encoding $false))

$out = "store\EditeurPDF-$msixVersion.msix"
$log = & $makeappx.FullName pack /d $pkg /p $out /o 2>&1
if ($LASTEXITCODE) { $log | Select-Object -Last 20; throw "makeappx a échoué." }
Write-Host ""
Write-Host "Paquet prêt pour Partner Center : $out"
