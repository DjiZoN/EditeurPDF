# Compile, signe et publie une nouvelle version sur GitHub.
# Usage : .\publish.ps1 -Version 0.38 [-Notes "Nouveautés…"]
param(
  [Parameter(Mandatory = $true)][string]$Version,
  [string]$Notes = "",
  [string]$Key = (Join-Path ([Environment]::GetFolderPath('MyDocuments')) "EditeurPDF-signature\signing_key.pem")
)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not (Test-Path $Key)) { throw "Clé privée introuvable : $Key" }
if (git status --porcelain) { throw "Des modifications ne sont pas commitées : faites un commit d'abord." }
$branch = git branch --show-current
$out = "release-$Version"
.\build.ps1 -Dist $out
$sha = (.\.venv\Scripts\python.exe sign_release.py $Version "$out\EditeurPDF.exe" $Key $out | Select-String "^SHA256").ToString().Split(" ")[1]
if (-not $sha) { throw "La signature a échoué." }
git push -u origin $branch
$body = @"
$Notes

**Mise à jour :** cliquez sur le bouton rouge dans l'application. Elle télécharge cette version, vérifie sa signature et son empreinte, l'installe, puis propose de redémarrer.

**Installation manuelle :** téléchargez ``EditeurPDF.exe`` ci-dessous.

**Vérifier le fichier :** ``Get-FileHash .\EditeurPDF.exe -Algorithm SHA256`` doit afficher ``$($sha.ToUpper())``

Windows SmartScreen peut afficher un avertissement au premier lancement manuel, car l'exécutable n'est pas signé avec un certificat : cliquez sur « Informations complémentaires », puis sur « Exécuter quand même ».
"@
gh release create "v$Version" "$out\EditeurPDF.exe" "$out\update.json" "$out\update.json.sig" `
  --repo DjiZoN/EditeurPDF --target $branch --title "Éditeur PDF V$Version" --notes $body --latest
Write-Host "Publié : https://github.com/DjiZoN/EditeurPDF/releases/tag/v$Version"
