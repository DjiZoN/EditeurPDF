# Compile Editeur PDF en un seul fichier .exe
param([string]$Dist = "dist")
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
.\.venv\Scripts\python.exe make_icon.py
if ($LASTEXITCODE) { throw "make_icon.py a échoué." }
# PyInstaller écrit sa progression sur stderr : ne pas la traiter comme une erreur
$ErrorActionPreference = "Continue"
.\.venv\Scripts\pyinstaller.exe --noconfirm --clean --onefile --windowed `
  --name "EditeurPDF" --icon app.ico --add-data "app.ico;." `
  --collect-data qtawesome `
  --exclude-module PySide6.QtWebEngineCore --exclude-module PySide6.QtWebEngineWidgets `
  --exclude-module PySide6.Qt3DCore --exclude-module PySide6.QtQuick --exclude-module PySide6.QtQml `
  --exclude-module PySide6.QtMultimedia --exclude-module PySide6.QtCharts --exclude-module PySide6.QtDataVisualization `
  --exclude-module PySide6.QtPdf --exclude-module PySide6.QtNetwork --exclude-module tkinter `
  --distpath $Dist main.py 2>&1 | ForEach-Object { "$_" }
if ($LASTEXITCODE) { throw "PyInstaller a échoué." }
$ErrorActionPreference = "Stop"
Write-Host "Executable : $Dist\EditeurPDF.exe"
