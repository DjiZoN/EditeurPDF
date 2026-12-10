# Éditeur PDF — V0.35

Un éditeur PDF qui fonctionne entièrement sur votre ordinateur, avec un thème sombre.

**Lancer l'application :** `dist\EditeurPDF.exe`. Vous pouvez copier ce fichier n'importe où : il fonctionne seul.
Vous pouvez aussi faire glisser un PDF sur l'exécutable ou dans la fenêtre.

## Fonctions

| Outil | Utilisation |
|---|---|
| Sélection (V) | Cliquez sur un élément pour le sélectionner, glissez pour le déplacer, utilisez la poignée pour le redimensionner. Double-clic pour modifier, Suppr pour effacer. |
| Remplir (F) | Cliquez sur un champ pour le remplir, cocher une case ou choisir une option. |
| Modifier texte (E) | Survolez le texte existant et cliquez dessus pour le remplacer. Laissez le champ vide pour supprimer le texte. |
| Ajouter texte (T) / Date (D) | Cliquez à l'endroit voulu. |
| Signature (S) | Dessinez votre signature, tapez-la ou importez une image. Elle est gardée pour les prochaines fois. |
| Image, Crochet ✓, Croix ✗ | Cliquez pour placer l'élément, ou glissez pour choisir sa taille. |
| Champ texte, Case à cocher, Choix unique (radio), Liste déroulante, Liste de choix | Créez de vrais formulaires PDF remplissables. |
| Surligner, Souligner, Barrer, Note, Crayon | Annotations. |
| Rectangle, Ellipse, Ligne, Flèche | Formes. Réglez la couleur, l'épaisseur et le remplissage dans la barre de style. |
| Effacer zone / Caviarder | Le contenu de la zone est supprimé définitivement (fond blanc ou bloc noir). |
| Pages (panneau de droite) | Pivoter, déplacer, insérer une page blanche, insérer un autre PDF, dupliquer ou supprimer une page. |

Les autres raccourcis : Ctrl+Z / Ctrl+Y (annuler / rétablir), Ctrl+S (enregistrer), Ctrl+molette (zoom) et le clic molette pour vous déplacer dans la page.

Le bouton « Exporter une copie aplatie » fusionne les signatures, les annotations et les champs dans la page. Le document final ne peut alors plus être modifié.

## Mises à jour

Au démarrage, l'application vérifie s'il existe une nouvelle version sur GitHub. Le résultat s'affiche dans le bouton en haut à droite :

- **en rouge** : une mise à jour est disponible (version actuelle → dernière version). Cliquez sur le bouton pour ouvrir la page de téléchargement ;
- **en gris** : « Version à jour V0.xx » (cliquez pour vérifier de nouveau).

## Sécurité

- **Rien n'est téléchargé ni exécuté automatiquement.** L'application lit seulement le numéro de la dernière version publiée, et vous installez la mise à jour vous-même depuis la page officielle `github.com/DjiZoN/EditeurPDF/releases`.
- La connexion se fait en HTTPS avec vérification du certificat, vers une adresse fixe écrite dans le code. La réponse est limitée en taille et le numéro de version est validé strictement.
- L'application ne contient aucun mot de passe ni jeton, et n'envoie aucune donnée personnelle. Vos PDF ne quittent jamais votre ordinateur.
- Chaque version publiée indique l'empreinte **SHA-256** de `EditeurPDF.exe`. Pour vérifier le fichier téléchargé :
  ```powershell
  Get-FileHash .\EditeurPDF.exe -Algorithm SHA256
  ```
- Les dépendances sont figées à des versions précises dans `requirements.txt`.

## Publier une nouvelle version

1. Changez `VERSION` dans `updater.py` (par exemple `0.36`). Gardez deux chiffres après le point : 0.36, 0.40…
2. Lancez `.\build.ps1`, puis faites un commit et un push sur `main`.
3. Créez la release : `gh release create v0.36 dist\EditeurPDF.exe --title "Éditeur PDF V0.36"`.

## Recompiler

```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\build.ps1
```
